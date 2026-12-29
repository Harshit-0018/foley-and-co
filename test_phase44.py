"""Seat turn ordering, recovery, pacing and cancellation under load."""
import asyncio
import threading
import unittest
from time import monotonic
from inbound_slots import RenderBudget
from seat_stress_check import line
from speech import Listener
from seat_entry import SeatStream
from studio import Call
from test_studio import start


class TurnTests(unittest.IsolatedAsyncioTestCase):
    async def test_only_confirmed_memory_survives_cut(self):
        link = line(2)
        c = link.call
        out = asyncio.Queue()
        def ack(name):
            link.process(dict(event='mark',streamSid=c.sid,mark=dict(name=name)))
        await link.answer(None,out.put,('seat','home'))
        await link.playback
        old = c.pending
        self.assertEqual(c.seat.choice,'home')
        await link.interrupt(out.put)
        ack(old)
        self.assertFalse(c.seat.choice)
        await link.answer(None,out.put,('seat','stay'))
        await link.playback
        ack(old)
        self.assertFalse(c.seat.heard)
        ack(c.pending)
        await link.interrupt(out.put)
        self.assertEqual(c.seat.choice,'stay')
        self.assertTrue(c.seat.heard)
        for key in ('mark_return_ms','decision_ms','narration_ms'):
            self.assertGreaterEqual(link.metrics[key],0)

    async def test_borrow_survives_cut(self):
        class Borrow:
            def transcribe(self,payload):
                return 'borrow'
        link = SeatStream(Call(lambda _:bytes(320)), Borrow())
        start(link.call)
        out = asyncio.Queue()
        await link.answer(bytes(320),out.put)
        await link.interrupt(out.put)
        self.assertTrue(link.call.seat.role)
        self.assertEqual(link.call.source,'studio')

    async def test_deadline_then_late_opening(self):
        budget = RenderBudget(1)
        link = line(0)
        link.run_native = budget.run
        link.first_output_timeout = .08
        out = asyncio.Queue()
        release = threading.Event()
        def delayed(draft,listener,audio):
            release.wait(3)
            draft.on_opening(bytes(320))
            draft.erase()
            return draft.say('late')
        link.voice_turn = delayed
        try:
            await link.answer(bytes(320),out.put)
            await link.playback
            self.assertEqual(link.metrics['timed_out'],1)
            self.assertTrue(budget.running)
            self.assertEqual([(await out.get())['event'] for _ in range(2)],['media','mark'])
        finally:
            release.set()
        while budget.running:
            await asyncio.sleep(.001)
        self.assertTrue(link.call.cue)
        self.assertTrue(out.empty())

    async def test_cancel_partial(self):
        link = line(1)
        link.listener = Listener.__new__(Listener)
        link.listener.model = object()
        began = asyncio.Event()
        async def blocked(*args):
            began.set()
            await asyncio.Event().wait()
        link.run_native = blocked
        link.progress([bytes(320)]*14)
        await began.wait()
        task = link.feeding
        await link.interrupt(asyncio.Queue().put)
        await asyncio.gather(task,return_exceptions=True)
        self.assertTrue(task.cancelled())
        self.assertIsNone(link.partial)

    async def test_slow_transport_does_not_burst(self):
        link = line(0)
        sent = []
        async def send(item):
            if not sent:
                await asyncio.sleep(.12)
            sent.append(monotonic())
        await link.play([{'event':'media'}]*4,send)
        self.assertTrue(all(b-a>.01 for a,b in zip(sent,sent[1:])))

    async def test_snapshots_skip_busy_chunks_and_flush_once(self):
        from speech import PartialTranscript
        from unittest.mock import Mock
        decoder = PartialTranscript(None)
        decoder.decoder = Mock()
        decoder.decoder.AcceptWaveform.side_effect = [True, False, False]
        decoder.decoder.Result.return_value = '{"text":"go"}'
        decoder.decoder.FinalResult.return_value = '{"text":"home"}'
        audio = bytes(range(256))*37
        for length in (2100,4200,5500,8200):
            decoder.feed(audio[:length])
        self.assertEqual(decoder.feed(audio,final=True),'go home')
        chunks = [args[0][0] for args in decoder.decoder.AcceptWaveform.call_args_list]
        self.assertEqual(list(map(len,chunks)),[4000,4000,len(audio)-8000])
        self.assertEqual(b''.join(chunks),audio)
        decoder.decoder.FinalResult.assert_called_once()
