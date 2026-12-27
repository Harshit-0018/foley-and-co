"""Deterministic tests for interrupted rendering, media timing and teardown."""
import asyncio
import threading
import unittest

from foley import knocks, packets
from phone_gateway import InboundClock
from rehearsal_stream import RehearsalStream
from studio import Call, FORMAT, WINDOW


class ClockTests(unittest.TestCase):
    def frame(self, chunk, timestamp, length=160):
        return dict(track='inbound', chunk=str(chunk), timestamp=str(timestamp),
                    payload=next(packets(bytes(length*2))))

    def test_gap_uses_previous_payload_size(self):
        clock=InboundClock()
        self.assertEqual(clock.advance(self.frame(1, 100, 80)),0)
        self.assertEqual(clock.advance(self.frame(2, 110)),0)
        self.assertEqual(clock.advance(self.frame(4, 150)),160)

    def test_bad_frames(self):
        for bad in (dict(timestamp='-1'),dict(chunk='0'),dict(track='outbound'),
                    dict(payload='****'),dict(payload=''),dict(timestamp='later')):
            with self.subTest(bad=bad),self.assertRaises(ValueError):
                InboundClock().advance({**self.frame(1,0),**bad})

    def test_reordered_audio(self):
        for frame in (self.frame(1,20), self.frame(2,5)):
            clock=InboundClock()
            clock.advance(self.frame(1,0))
            with self.assertRaises(ValueError):
                clock.advance(frame)


class StreamControls(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.entered=threading.Event()
        self.release=threading.Event()
        self.finished=threading.Event()
        def voice(line):
            if line!=self.link.call.welcome:
                self.entered.set()
                self.release.wait(4)
                self.finished.set()
            return bytes(320)
        self.link=RehearsalStream(Call(voice))
        self.inputs=asyncio.Queue()
        self.outputs=asyncio.Queue()
        self.seq=0
        async def source():
            while True:
                yield await self.inputs.get()
        self.task=asyncio.create_task(self.link.run(source(),self.outputs.put))
        self.addAsyncCleanup(self.finish)
        self.issue('start',start=dict(streamSid='test',mediaFormat=FORMAT))
        await self.expect_event('media')
        mark=await self.expect_event('mark')
        self.issue('mark',mark=mark['mark'])

    def issue(self,event,**extra):
        self.seq+=1
        self.inputs.put_nowait(dict(event=event,streamSid='test',sequenceNumber=str(self.seq),**extra))

    def key(self,digit):
        self.issue('dtmf',dtmf=dict(digit=digit))

    async def expect_event(self,name):
        out=await asyncio.wait_for(self.outputs.get(),2)
        self.assertEqual(out['event'],name)
        return out

    async def finish(self):
        self.release.set()
        if not self.task.done():
            self.issue('stop')
            await asyncio.wait_for(self.task,2)
        self.assertFalse(self.link.call.cue or self.link.call.pitches or self.link.call.layers)
        self.assertIsNone(self.link.call.sid)

    async def test_erase_during_native_voice(self):
        self.key('2')
        self.assertTrue(await asyncio.to_thread(self.entered.wait,2))
        self.key('0')
        await self.expect_event('clear')
        self.release.set()
        self.assertTrue(await asyncio.to_thread(self.finished.wait,2))
        await asyncio.sleep(.05)
        self.assertFalse(self.link.call.cue or self.link.call._audio or self.link.chat)
        self.assertTrue(self.outputs.empty())
        self.assertEqual(self.link.metrics['cancelled'],1)

    async def test_timeout_does_not_restore_cancelled_output(self):
        self.link.turn_timeout=.08
        self.link.retry_audio=bytes(320)
        self.key('2')
        await self.expect_event('media')
        mark=await self.expect_event('mark')
        self.assertEqual(self.link.metrics['timed_out'],1)
        self.release.set()
        self.issue('mark',mark={'name':'wrong'})
        await asyncio.sleep(.05)
        self.assertEqual(self.link.call.pending,mark['mark']['name'])
        self.assertEqual(self.link.metrics['stale_marks'],1)
        self.assertTrue(self.outputs.empty())

    async def test_stop_during_recorded_scene(self):
        self.key('1')
        for frame in packets(knocks().ljust(WINDOW,b'\0')):
            self.issue('media',media=dict(track='inbound',payload=frame))
        self.assertTrue(await asyncio.to_thread(self.entered.wait,2))
        self.issue('stop')
        await asyncio.wait_for(self.task,1)
        self.release.set()
        self.assertTrue(self.outputs.empty())
        self.assertEqual(self.link.call.state,'closed')

    async def test_short_gap_preserves_sample_time(self):
        self.key('1')
        payload=next(packets(b'\x01\x30'*160))
        self.issue('media',media=dict(track='inbound',payload=payload),_missing_samples=80)
        await asyncio.sleep(.04)
        self.assertEqual(len(self.link.call.buffer),480)
        self.assertEqual(self.link.call.buffer[:160],bytes(160))
        self.assertEqual(self.link.metrics['missing_samples'],80)

    async def test_large_gap_stops_without_reclassification(self):
        self.key('1')
        self.issue('media',media=dict(track='inbound',payload=next(packets(knocks()))),_missing_samples=1601)
        with self.assertRaises(ValueError):
            await self.task


class EarlyOpening(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        from unittest.mock import Mock
        from test_studio import start, digit
        self.heard = asyncio.Event()
        self.release = threading.Event()
        self.sent = []
        gate = self.release

        class Writer:
            def payoff(self, *args):
                gate.wait(3)
                return 'The submarine discovers a pink whale.'

        def voice(line):
            # Leave a partial frame. Splicing must preserve its remaining samples.
            return b'\x10\x05' * 343

        listener = Mock()
        listener.transcribe.return_value = 'improvise a submarine rescue'
        self.link = RehearsalStream(Call(voice,writer=Writer()),listener)
        start(self.link.call)
        digit(self.link.call,'2')
        self.link.call.pending = None
        self.link.call.state = 'ready'

    async def send(self, event):
        self.sent.append(event)
        if event['event']=='media':
            self.heard.set()

    async def asyncTearDown(self):
        self.release.set()
        await self.link.abandon()
        await self.link.cancel()

    async def begin(self):
        self.link.job = asyncio.create_task(self.link.answer(bytes(640),self.send))
        await asyncio.wait_for(self.heard.wait(),1)
        self.assertFalse(self.link.job.done())
        self.assertIsNone(self.link.call.custom)

    async def test_early_opening_rejoins_exactly_once(self):
        await self.begin()
        self.release.set()
        await self.link.job
        await self.link.playback
        self.assertIsNone(self.link.call.on_opening)
        expected = self.link.call.perform(True)
        self.assertEqual(self.sent[:-1],expected[:-1])
        self.assertEqual(self.sent[-1]['event'],'mark')
        self.assertEqual(self.link.metrics['frames'],len(expected)-1)

    async def test_cut_during_opening(self):
        await self.begin()
        await self.link.interrupt(self.send)
        self.release.set()
        count = len(self.sent)
        await asyncio.sleep(.08)
        self.assertEqual(count,len(self.sent))
        self.assertEqual(self.sent[-1]['event'],'clear')
        self.assertIsNone(self.link.call.custom)
        self.assertFalse(self.link.call.pitches)

    async def test_deadline_clears_opening_before_recovery(self):
        self.link.turn_timeout = .18
        self.link.retry_audio = bytes(320)
        await self.begin()
        await self.link.job
        await self.link.playback
        self.assertEqual([e['event'] for e in self.sent[-3:]],['clear','media','mark'])
        self.assertFalse(self.link.call.custom)
