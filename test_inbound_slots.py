"""Loopback-only admission, media isolation and redial regressions."""
from contextlib import ExitStack
import asyncio
import threading
import time
import os
from unittest import TestCase, IsolatedAsyncioTestCase
from unittest.mock import Mock, patch
from xml.etree.ElementTree import fromstring

from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect
from twilio.request_validator import RequestValidator

from foley import knocks, packets, decode
from sound import trim
from inbound_slots import InboundLine, Slots, RenderBudget
from phone_voice import respond
from phone_app import create_app, create_inbound_app
from pilot_check import fields, origin, account
from seat_entry import SeatStream
from studio import Call, FORMAT, WINDOW


def call_id(i):
    return f'CA{i:032x}'


def stream_id(i):
    return f'MZ{i:032x}'


class AdmissionTests(TestCase):
    def test_timeouts_and_one_use(self):
        now = 0
        slots = Slots(InboundLine(account, fields['To']), capacity=1, clock=lambda: now)
        ticket = slots.reserve(fields)
        other = dict(fields, CallSid=call_id(1))
        self.assertIsNone(slots.reserve(other))
        now = 30
        with self.assertRaises(ValueError):
            slots.claim(fields['CallSid'], ticket)
        self.assertFalse(slots.pending)
        second = slots.reserve(other)
        slots.claim(call_id(1), second)
        with self.assertRaises(ValueError):
            slots.claim(call_id(1), second)
        now = 400
        self.assertIsNone(slots.reserve(fields))
        slots.release(call_id(1))
        self.assertTrue(slots.reserve(fields))

    def test_factories_are_disjoint(self):
        for mode in ('', 'one-inbound-test', 'rehearsal'):
            with patch.dict(os.environ, FOLEY_PHONE_MODE=mode):
                self.assertFalse(create_inbound_app().routes)
        with patch.dict(os.environ, FOLEY_PHONE_MODE='repeat-inbound'):
            self.assertFalse(create_app().routes)


class RepeatTests(TestCase):
    def setUp(self):
        self.sessions = []
        token = 'local-repeat-test'
        self.signer = RequestValidator(token)
        env = dict(FOLEY_PUBLIC_ORIGIN=origin, TWILIO_ACCOUNT_SID=account,
                   FOLEY_PHONE_NUMBER=fields['To'], TWILIO_AUTH_TOKEN=token,
                   FOLEY_PHONE_MODE='repeat-inbound')

        def factory():
            session = SeatStream(Call(lambda _: bytes(320)), Mock())
            self.sessions.append(session)
            return session

        self.config, self.factory = env, factory
        with patch.dict(os.environ, env, clear=True), patch('phone_app.load_sessions', return_value=factory):
            self.client = self.enterContext(TestClient(create_inbound_app()))

    def headers(self, path, data):
        return {'X-Twilio-Signature': self.signer.compute_signature(origin + path, data)}

    def ticket(self, i, **changes):
        data = dict(fields, CallSid=call_id(i), From=f'+1202555011{i%2}')
        data.update(changes)
        r = self.client.post('/voice', data=data, headers=self.headers('/voice', data))
        self.assertEqual(r.status_code, 200)
        root = fromstring(r.content)
        if root.find('Reject') is None:
            return root.find('Connect/Stream/Parameter').get('value')

    def connect(self, stack, i, ticket, **changes):
        ws = stack.enter_context(self.client.websocket_connect('/media', headers=self.headers('/media', {})))
        ws.send_json(dict(event='connected', protocol='Call', version='1.0.0'))
        start = dict(streamSid=stream_id(i), callSid=call_id(i), accountSid=account,
                     mediaFormat=FORMAT, tracks=['inbound'], customParameters=dict(ticket=ticket))
        start.update(changes)
        ws.send_json(dict(event='start', streamSid=stream_id(i), sequenceNumber='1', start=start))
        self.read(ws, i, welcome=True)
        self.read(ws, i, options=True)
        return ws

    def push(self, ws, i, n, event, **kw):
        ws.send_json(dict(event=event, streamSid=stream_id(i), sequenceNumber=str(n+2), **kw))

    def read(self, ws, i, welcome=False, options=False):
        frames = []
        while True:
            msg = ws.receive_json()
            self.assertEqual(msg['streamSid'], stream_id(i))
            if msg['event'] == 'media':
                frames.append(msg['media']['payload'])
            if msg['event'] == 'mark':
                if welcome:
                    self.push(ws, i, 0, 'mark', mark=msg['mark'])
                if options:
                    self.push(ws, i, 1, 'mark', mark=msg['mark'])
                self.assertTrue(frames)
                return frames

    def stop(self, ws, i, n=2):
        self.push(ws, i, n, 'stop', stop=dict(accountSid=account, callSid=call_id(i)))
        with self.assertRaises(WebSocketDisconnect) as closed:
            ws.receive_json()
        self.assertEqual(closed.exception.code, 1000)

    def test_redials_and_abrupt_disconnect(self):
        for i in range(12):
            with ExitStack() as stack:
                ws = self.connect(stack, i, self.ticket(i))
                self.assertIsNone(self.ticket(i))
                if i % 2:
                    self.stop(ws, i)
            self.assertEqual(self.sessions[-1].call.state, 'closed')
            self.assertIsNone(self.ticket(i))

    def test_invalid_requests_never_consume_another_stream(self):
        self.assertEqual(self.client.post('/voice', data=fields).status_code, 403)
        with self.assertRaises(WebSocketDisconnect):
            with self.client.websocket_connect('/media'):
                self.fail('Unsigned upgrade')
        for change in [dict(To='+12025550999'), dict(Direction='outbound-api'),
                       dict(AccountSid='AC'+'9'*32), dict(CallSid='bad')]:
            self.assertIsNone(self.ticket(1, **change))
        ticket = self.ticket(1)
        with ExitStack() as stack:
            for change in [dict(accountSid='wrong'), dict(tracks=['outbound']),
                           dict(streamSid=stream_id(2)), dict(customParameters={'ticket':'wrong'})]:
                with self.assertRaises(WebSocketDisconnect):
                    self.connect(stack, 1, ticket, **change)
            ws = self.connect(stack, 1, ticket)
            with self.assertRaises(WebSocketDisconnect):
                self.connect(stack, 1, ticket)
            self.assertTrue(self.ticket(2))
            self.assertTrue(self.ticket(3))
            self.assertIsNone(self.ticket(4))
            self.stop(ws, 1)
            self.assertTrue(self.ticket(4))

    def test_bad_media_or_stop_releases_slot(self):
        for i in range(6):
            with ExitStack() as stack:
                ws = self.connect(stack, i, self.ticket(i))
                if i % 2:
                    self.push(ws, i, 2, 'stop', stop=dict(callSid=call_id(i+1), accountSid=account))
                else:
                    self.push(ws, i, 2, 'media', media=dict(track='inbound', payload='AAAA'))
                with self.assertRaises(WebSocketDisconnect) as closed:
                    ws.receive_json()
                self.assertEqual(closed.exception.code, 1008)

    def test_two_rounds_of_three_distinct_recordings_and_replays(self):
        for base in (0, 3):
            with ExitStack() as stack:
                streams = {i:self.connect(stack, i, self.ticket(i)) for i in range(base, base+3)}
                self.assertIsNone(self.ticket(50))
                expected = {}
                for i, ws in streams.items():
                    self.push(ws, i, 2, 'dtmf', dtmf=dict(digit='1'))
                    take = knocks()
                    pcm = (take[:9600] + bytes(4000*(i%3)) + take[9600:]).ljust(WINDOW, b'\0')
                    frames = list(packets(pcm[:WINDOW]))
                    expected[stream_id(i)] = trim(decode(frames))
                    for k, frame in enumerate(frames):
                        self.push(ws, i, k+3, 'media', media=dict(track='inbound', payload=frame,
                                  timestamp=str(20*k), chunk=str(k+1)))
                cuts = {i:self.read(ws, i) for i, ws in streams.items()}
                self.assertEqual({s.call.sid:s.call.cue for s in self.sessions[-3:]}, expected)
                self.assertEqual(len({tuple(cut) for cut in cuts.values()}), 3)
                for i, ws in streams.items():
                    self.push(ws, i, k+4, 'dtmf', dtmf=dict(digit='3'))
                for i, ws in streams.items():
                    self.assertEqual(self.read(ws, i), cuts[i])
                    self.stop(ws, i, k+5)
            self.assertTrue(all(s.call.state == 'closed' and not s.call.cue for s in self.sessions))

    def test_disconnect_during_render_releases_capacity(self):
        entered, finish = threading.Event(), threading.Event()

        def busy(_):
            entered.set()
            finish.wait(5)
            return bytes(320)

        try:
            with ExitStack() as stack:
                ws = self.connect(stack, 1, self.ticket(1))
                self.assertTrue(self.ticket(2))
                self.assertTrue(self.ticket(3))
                self.sessions[-1].call.voice = busy
                self.push(ws, 1, 2, 'dtmf', dtmf=dict(digit='2'))
                self.assertTrue(entered.wait(2))
                before = time.monotonic()
            self.assertEqual(self.sessions[-1].call.state, 'closed')
            self.assertFalse(self.sessions[-1].call.cue)
            self.assertTrue(self.ticket(4))
            self.assertLess(time.monotonic() - before, 2)
        finally:
            finish.set()

    def test_drain_honors_pending_then_fresh_instance_accepts(self):
        ticket = self.ticket(1)
        state = self.client.app.state
        state.drain()
        self.assertFalse(state.drained())
        self.assertIsNone(self.ticket(2))
        with ExitStack() as stack:
            ws = self.connect(stack, 1, ticket)
            self.assertFalse(state.drained())
            self.stop(ws, 1)
        self.assertTrue(state.drained())
        self.assertIsNone(self.ticket(3))
        with patch.dict(os.environ, self.config, clear=True), patch('phone_app.load_sessions', return_value=self.factory):
            with TestClient(create_inbound_app()) as self.client, ExitStack() as stack:
                self.stop(self.connect(stack, 4, self.ticket(4)), 4)


class WorkerTests(IsolatedAsyncioTestCase):
    async def test_abandoned_native_job_stays_counted(self):
        pool = RenderBudget(1)
        entered, finish = threading.Event(), threading.Event()

        def work():
            entered.set()
            finish.wait(3)

        task = asyncio.create_task(pool.run(work))
        try:
            self.assertTrue(await asyncio.to_thread(entered.wait, 2))
            task.cancel()
            with self.assertRaises(asyncio.CancelledError):
                await task
            with self.assertRaises(RuntimeError):
                await pool.run(str, 42)
        finally:
            finish.set()
        async with asyncio.timeout(2):
            while pool.running:
                await asyncio.sleep(.01)
        self.assertEqual(await pool.run(str, 42), '42')

    def test_borrow_without_recording(self):
        call = Call(lambda _:bytes(320))
        listener = Mock()
        listener.transcribe.return_value = 'do not record me'
        respond(call, listener, bytes(320))
        self.assertIn('borrow studio knocks', call.info['lines'][0])
        self.assertFalse(call.cue)
