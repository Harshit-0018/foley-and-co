"""Test the audible result after two mu-law conversions. No speech model needed."""
import asyncio
import audioop
import unittest
from unittest.mock import Mock

from foley import bursts, decode, knocks, packets
from seat_audio import pattern
from seat_dialogue import Memory
from seat_entry import SeatStream, seat_voice
from soundcast import seat_turn, SCORE
from studio import Call
from test_studio import start

PATTERNS = ((0,180,820), (0,600,820), (0,230), (0,130,400,600))


def taps(times):
    hit = knocks()[1600:2880]
    pcm = bytearray((times[-1]+160)*16)
    for ms in times:
        pcm[ms*16:ms*16+len(hit)] = hit
    return decode(packets(pcm))


class Answer(unittest.TestCase):
    def setUp(self):
        self.c = Call(lambda _: bytes(320))
        start(self.c)
        self.c.source = 'mic'
        self.c.cue = taps(PATTERNS[0])
        seat_turn(self.c, 'cast bell')

    def test_audio_on_the_wire_and_replay(self):
        c = self.c
        for times in PATTERNS:
            c.cue = taps(times)
            seat_turn(c, 'cast steps')
            replies = []
            for choice in ('home', 'stay'):
                events = seat_turn(c, choice)
                pcm = decode(e['media']['payload'] for e in events if e['event']=='media')
                self.assertEqual(c.custom[-1], SCORE[choice])
                self.assertEqual(pcm[:len(c.cue)], c.cue)
                self.assertLess(audioop.max(pcm,2), 30000)
                attacks = bursts(pcm)
                self.assertEqual(len(attacks), 2*len(times))
                for group in (attacks[:len(times)],attacks[len(times):]):
                    gaps = [round(1000*(b-a)) for a,b in zip(group,group[1:])]
                    expected = [b-a for a,b in zip(times,times[1:])]
                    self.assertLessEqual(max(abs(x-y) for x,y in zip(gaps,expected)), 60)
                replies.append(pcm)
                replay = decode(e['media']['payload'] for e in c.perform(True) if e['event']=='media')
                self.assertTrue(replay.endswith(pcm))
            self.assertNotEqual(*replies)

    def test_confidence_credit_and_reset(self):
        for times in ((0,), (0,100,400), (0,200,400,600,800)):
            self.assertFalse(pattern(taps(times)))
        self.assertFalse(pattern(bytes(48000)))
        self.assertFalse(pattern(bytes([0,32])*20000))
        for source, gap in [('studio',False),('mic',True)]:
            self.c.source, self.c.take_gap = source, gap
            seat_turn(self.c,'cast bell')
            seat_turn(self.c,'stay')
            self.assertFalse(self.c.seat.beats)
            self.assertIn('studio rhythm',self.c.info['lines'][0])
            self.assertNotIn('your rhythm',self.c.info['lines'][0])
        self.c.erase()
        self.assertEqual(self.c.seat, Memory())

    def test_long_explanation_survives_a_half_second_pause(self):
        window = SeatStream(self.c,Mock()).window
        sound = bytes([0,30])*160
        events = list(window.push(sound*50+bytes(320*25)+sound*15+bytes(320*30)))
        self.assertEqual([kind for kind,_ in events], ['interrupt','utterance'])
        self.assertGreater(len(events[1][1]),320*90)

    def test_topic_needs_confirmation(self):
        c = self.c
        def say(words):
            listener = Mock()
            listener.transcribe.return_value = words
            seat_voice(c,listener,bytes(320))
        say('they because the audience needs you')
        self.assertFalse(c.seat.choice)
        self.assertEqual(c.seat.pending_topic,'audience')
        say('stay')
        self.assertEqual(c.seat.reason,'audience')
        self.assertFalse(c.seat.pending_topic)
        self.assertIn('pause before',c.info['lines'][0])
        say('because noise because the plate')
        say('do not go home')
        self.assertEqual(c.seat.choice,'stay')
        self.assertFalse(c.seat.pending_topic)
        say('home')
        self.assertFalse(c.seat.reason)


class Cut(unittest.IsolatedAsyncioTestCase):
    async def test_erase_while_rendering(self):
        import threading
        entered, release = threading.Event(), threading.Event()

        def voice(line):
            if 'Nell answers' in line:
                entered.set()
                release.wait(4)
            return bytes(320)

        c = Call(voice)
        start(c)
        c.source, c.cue = 'mic', taps(PATTERNS[0])
        seat_turn(c, 'cast steps')
        adapter = SeatStream(c, None)
        adapter.disclosed = True
        sent = asyncio.Queue()
        adapter.job = asyncio.create_task(adapter.answer(None,sent.put,('seat','home')))
        try:
            first = await asyncio.wait_for(sent.get(), 1)
            self.assertEqual(first['event'],'media')
            self.assertTrue(await asyncio.to_thread(entered.wait,1))
            await adapter.interrupt(sent.put)
            adapter.process(dict(event='dtmf',dtmf=dict(digit='0')))
        finally:
            release.set()
        await asyncio.sleep(.05)
        self.assertIsNone(adapter.playback)
        self.assertFalse(c.cue or c.custom)
        self.assertEqual(c.seat,Memory())
        while not sent.empty():
            self.assertNotEqual(sent.get_nowait()['event'],'mark')
