"""Synthetic phone tests. No carrier, network, model files or microphone needed."""
import asyncio
import unittest
from unittest.mock import Mock

from foley import packets, knocks
from seat_entry import SeatStream, seat_voice, WELCOME, ERASED, OFFER, RETRY, OPTIONS
from soundcast import SCORE
from studio import Call, FORMAT, WINDOW


class Entry(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.events = asyncio.Queue()
        self.out = asyncio.Queue()
        self.seq = 0
        self.listener = Mock()
        self.listener.transcribe.return_value = 'borrow'
        self.call = Call(lambda line: bytes(320))
        self.link = SeatStream(self.call, self.listener)

        async def source():
            while True:
                yield await self.events.get()

        self.task = asyncio.create_task(self.link.run(source(), self.out.put))
        self.addAsyncCleanup(self.finish)
        self.issue('start', start=dict(streamSid='test', mediaFormat=FORMAT))
        self.welcome = await self.mark()
        self.assertEqual(self.call.info['lines'], [WELCOME])

    async def finish(self):
        if not self.task.done():
            self.issue('stop')
        await asyncio.wait_for(self.task, 3)
        self.assertFalse(self.call.cue or self.call.custom or self.call.buffer or self.call.info)
        self.assertFalse(self.link.chat or self.link.window.samples or self.link.window.before)

    def issue(self, event, **fields):
        self.seq += 1
        self.events.put_nowait(dict(event=event, streamSid='test', sequenceNumber=str(self.seq), **fields))

    def key(self, digit):
        self.issue('dtmf', dtmf=dict(digit=digit))

    def ack(self, mark):
        self.issue('mark', mark=mark)

    def media(self, pcm):
        for p in packets(pcm):
            self.issue('media', media=dict(track='inbound', payload=p))

    async def mark(self):
        async with asyncio.timeout(6):
            while True:
                item = await self.out.get()
                if item['event'] == 'mark':
                    return item['mark']

    async def ready(self):
        self.ack(self.welcome)
        self.ack(await self.mark())
        self.assertEqual(self.call.info['lines'], [OPTIONS])

    async def test_wait_for_notice_before_speech_or_taps(self):
        self.ack({'name':'stale'})
        self.key('1')
        self.media(knocks().ljust(WINDOW, b'\0'))
        self.ack(self.welcome)
        self.media(bytes(1600))
        self.key('2')
        await self.mark()
        self.listener.transcribe.assert_not_called()
        self.assertTrue(self.link.chat)
        self.assertEqual(self.call.source, 'studio')
        self.assertIn('studio knocks', self.call.custom[1])
        self.assertEqual(self.call.custom[0], SCORE['opening'])

    async def test_record_auto_cast_then_keypad_switch_and_replay(self):
        await self.ready()
        self.key('1')
        self.media(knocks().ljust(WINDOW, b'\0'))
        self.ack(await self.mark())
        cue = self.call.cue
        self.assertTrue(cue)
        self.assertEqual(self.call.source, 'mic')
        self.assertIn('Your sound', self.call.custom[1])
        for digit, ending in [('5','home'), ('6','stay'), ('3','stay')]:
            self.key(digit)
            self.ack(await self.mark())
            self.assertEqual(self.call.custom[-1], SCORE[ending])
            self.assertEqual(self.call.cue, cue)
        self.listener.transcribe.assert_not_called()

    async def test_borrow_by_speech_then_home_without_pound(self):
        await self.ready()
        for text in ['borrow', 'go home']:
            self.listener.transcribe.return_value = text
            self.media(b'\x00\x20'*3200 + bytes(12800))
            self.ack(await self.mark())
        self.assertEqual(self.call.source, 'studio')
        self.assertEqual(self.call.custom[-1], SCORE['home'])
        self.assertEqual(self.listener.transcribe.call_count, 2)

    async def test_silent_take_offers_borrow(self):
        await self.ready()
        self.key('1')
        self.media(bytes(WINDOW))
        self.ack(await self.mark())
        self.assertEqual(self.call.info['lines'], [RETRY])
        self.assertFalse(self.call.cue)
        self.key('7')
        await self.mark()
        self.assertEqual(self.call.source, 'studio')

    async def test_silence_prompts_once_then_exits(self):
        self.link.idle_seconds = .08
        await self.ready()
        self.ack(await self.mark())
        self.assertEqual(self.call.info['lines'], [OFFER])
        await self.mark()
        await asyncio.wait_for(self.task, 2)
        self.assertTrue(self.out.empty())
        self.assertEqual(self.call.state, 'closed')

    async def test_zero_cancels_capture_and_silences_recognition(self):
        await self.ready()
        self.key('1')
        self.media(knocks()[:6400])
        self.key('0')
        self.ack(await self.mark())
        self.assertEqual(self.call.info['lines'], [ERASED])
        self.assertFalse(self.call.buffer or self.call.cue or self.link.chat)
        self.media(knocks().ljust(WINDOW, b'\0'))
        self.key('3')
        await self.mark()
        self.assertFalse(self.call.cue or self.call.custom)
        self.listener.transcribe.assert_not_called()

    async def test_zero_during_playback_blocks_late_mark_and_replay(self):
        await self.ready()
        self.key('2')
        async with asyncio.timeout(3):
            while (await self.out.get())['event'] != 'media':
                pass
        old = self.call.pending
        self.key('0')
        self.ack(await self.mark())
        self.ack({'name':old})
        self.key('3')
        await self.mark()
        self.assertFalse(self.link.chat or self.call.cue or self.call.custom or self.call.rhythm)
        self.assertFalse(self.call.history or self.call.pitches or self.call.dialogue.turns)
        self.assertNotIn(SCORE['opening'], self.call._audio)

    async def test_decline_and_speech_cannot_authorize_recording(self):
        for text in ['no recording', 'record', 'one', 'record ambience', 'do not record me']:
            self.listener.transcribe.return_value = text
            seat_voice(self.call, self.listener, bytes(320))
            self.assertEqual(self.call.info['lines'], [OFFER])
            self.assertFalse(self.call.cue or self.call.buffer)
            self.assertNotEqual(self.call.state, 'recording')

    async def test_erase_before_disclosure_does_not_enable_speech(self):
        self.key('0')
        self.ack(self.welcome)
        self.ack(await self.mark())
        self.ack(await self.mark())
        self.assertFalse(self.link.chat)
        self.assertEqual(self.call.info['lines'], [ERASED])
        self.key('2')
        await self.mark()
        self.assertIn('Five for home', self.call.custom[-1])
        self.assertNotIn('Say home', self.call.custom[-1])
        self.key('5')
        await self.mark()
        self.assertEqual(self.call.custom[-1], SCORE['home'])

    async def test_keypad_can_interrupt_options_without_pound(self):
        self.ack(self.welcome)
        self.key('2')
        await self.mark()
        self.assertTrue(self.link.chat)
        self.assertEqual(self.call.source, 'studio')
        self.assertEqual(self.call.custom[0], SCORE['opening'])

    async def test_unrecognized_speech_never_records_or_switches_story(self):
        await self.ready()
        self.key('2')
        await self.mark()
        original = self.call.custom
        for text in ('record ambience', 'add accent', 'do not go home', 'play the last broadcast'):
            self.listener.transcribe.return_value = text
            seat_voice(self.call, self.listener, bytes(320))
            self.assertNotEqual(self.call.state, 'recording')
            self.assertEqual(self.call.custom, original)
        self.listener.transcribe.return_value = 'what scene are we making'
        seat_voice(self.call, self.listener, bytes(320))
        self.assertIn('The Last Seat', self.call.info['lines'][0])
        self.assertNotIn('Piano', self.call.info['lines'][0])
