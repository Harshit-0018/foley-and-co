"""Conversation, privacy and actual playback interruption regressions."""
import asyncio
import unittest

from seat_dialogue import interpret
from speech import Listener
from seat_stress_check import line
from soundcast import seat_turn
from test_phase46 import speak


class Callbacks(unittest.TestCase):
    def setUp(self):
        self.call = line(0).call
        self.addCleanup(self.call.close)

    def test_conversation_across_reversals(self):
        c = self.call
        speak(c, 'Call me Mira')
        speak(c, 'Go home because dinner is ready')
        self.assertIn('in person', speak(c, 'And her?'))
        self.assertIn('train', speak(c, 'Where does my sound fit in?'))
        speak(c, 'Hold on, stay on air because of the storm')
        self.assertIn('second microphone', speak(c, 'Would Nell understand that choice?'))
        self.assertIn('two voices', speak(c, 'And them?'))
        self.assertIn('table', speak(c, 'Why did I originally choose that?'))
        speak(c, 'Sorry I meant go home because family matters')
        before = c.seat
        self.assertIn('table', speak(c, 'What was my original reason?'))
        reply = speak(c, 'What changed between the two?')
        for token in ('mira','warning','family'):
            self.assertIn(token,reply)
        self.assertNotIn('table', reply)
        self.assertEqual(c.seat,before)

    def test_topic_follow_up_across_three_choices(self):
        c = self.call
        speak(c, 'Go home because dinner is ready')
        speak(c, 'Stay on air because the storm is coming')
        speak(c, 'Go home because of family')
        before = c.seat
        self.assertIn('at first',speak(c,'Well, what about the dinner?'))
        self.assertIn('stay ending',speak(c,'And the storm?'))
        self.assertIn('home ending',speak(c,'What did I say about family?'))
        self.assertIn("don't remember",speak(c,'Did I mention music?'))
        self.assertEqual(c.seat,before)

    def test_no_inferred_or_raw_first_reason(self):
        c = self.call
        speak(c,'Go home because confidential orchid')
        speak(c,'Stay on air because listeners')
        self.assertIn("don't have",speak(c,'What was my first reason?'))
        self.assertNotIn('orchid',str(c.seat))
        self.assertNotIn('orchid',speak(c,'Compare my choices'))
        self.assertNotIn('orchid',str(c._audio))

    def test_fresh_take(self):
        c = self.call
        speak(c,'Stay because listeners')
        seat_turn(c,'cast rain')
        self.assertFalse(c.seat.first_image)
        self.assertIn('both endings',speak(c,'And before that?'))
        speak(c,'Go home because family')
        self.assertTrue(c.seat.first_image)
        c.erase()
        self.assertFalse(c.seat.first_image or c.seat.previous_image)

    def test_support_never_selects(self):
        c = self.call
        self.assertIn('still open',speak(c,'Wait, let me finish'))
        self.assertFalse(c.seat.choice)
        speak(c,'Stay on air')
        before = c.seat
        for words, detail in [('I feel so homesick','other microphone'),
                              ('I am relieved','two voices'),
                              ('Sorry I interrupted you','stay ending'),
                              ("That's not what I meant",'listening')]:
            self.assertIn(detail,speak(c,words))
            self.assertEqual(before,c.seat)

    def test_complete_replacement_only(self):
        for text in ('stay hold on maybe go home','stay hold on','hang on do not stay',
                     'go home let me start over stay or go home','hold on should you stay'):
            self.assertEqual(interpret(text),('',''),text)
        self.assertEqual(interpret('stay hold on please take the train'),('home',''))


class Interruption(unittest.IsolatedAsyncioTestCase):
    async def test_long_pause_speculation_is_private(self):
        for quiet, expected in [(9,False),(10,True),(100,False)]:
            link = line(0)
            self.addCleanup(link.call.close)
            link.listener = Listener.__new__(Listener)
            link.listener.model = object()
            before = link.call.seat
            flags = []

            async def record(action,pcm,predict):
                flags.append(predict)

            link.run_native = record
            voiced = 160 if quiet == 100 else 100
            link.progress([b'AB'*160]*voiced+[bytes(320)]*quiet, 15)
            await link.feeding
            self.assertEqual(flags,[expected])
            self.assertEqual(before,link.call.seat)
            self.assertIsNone(link.call.pending)

    async def test_interrupted_change_ignores_late_mark(self):
        link = line(0)
        c = link.call
        self.addCleanup(c.close)
        speak(c,'Go home because dinner')
        c.pending = None
        c.state = 'ready'
        before = c.seat
        out = asyncio.Queue()
        async with asyncio.timeout(6):
            await link.answer(None,out.put,('seat','stay because storm'))
            self.assertEqual(c.seat.choice,'stay')
            stale = c.pending
            self.assertTrue(stale)
            await link.interrupt(out.put)
            link.process(dict(event='mark',streamSid=c.sid,mark=dict(name=stale)))
            self.assertEqual(before,c.seat)
            self.assertIn('home ending',speak(c,'Hold on let me finish'))
            speak(c,'Hang on stay because music')
            reply = speak(c,'Compare my choices')
            self.assertIn('table',reply)
            self.assertIn('song',reply)
            self.assertNotIn('warning',reply)


class ReasonRecovery(unittest.TestCase):
    def test_requires_two_full_matches_and_grounding(self):
        from unittest.mock import patch
        from seat_entry import reason_command
        sentence = 'stay on air because people are listening'
        raw = 'stay on their because people are listening'
        with patch('seat_rescue.decoder', return_value=object()), \
             patch('seat_rescue.read',return_value=sentence) as decode:
            self.assertEqual(reason_command(bytes(36000),raw),sentence)
            self.assertEqual(decode.call_count,2)
            decode.side_effect = [sentence, 'go home']
            self.assertFalse(reason_command(bytes(36000),raw))
            decode.reset_mock()
            for text in ('stay on their because maybe family matters', 'go down because nobody knows',
                         'stay on their because family will not wait','go down because family matters?',
                         'go down because family wants you to stay','go down because erase my family',
                         'stay on their because nobody knows', 'hang on because family matters',
                         'stay on their because people are not listening','go home because dinner'):
                self.assertFalse(reason_command(bytes(36000),text))
            decode.assert_not_called()

    def test_retraction_requires_complete_corroborated_switch(self):
        from unittest.mock import patch
        from seat_entry import spoken_revision
        audio = bytes(32000)
        with patch('seat_rescue.decoder',return_value=object()), \
             patch('seat_rescue.read',return_value='go home actually stay') as read:
            self.assertEqual(spoken_revision(audio,'no actually say'),'go home actually stay')
            self.assertEqual(read.call_count,2)
            read.reset_mock()
            for words in ('no actually','no actually not','no actually never','no actually stop',
                          'no actually maybe','no actually stay?', 'no actually do not stay'):
                self.assertFalse(spoken_revision(audio,words))
            read.assert_not_called()
            self.assertFalse(spoken_revision(audio,'no actually home'))
            self.assertFalse(spoken_revision(audio,'no wait say'))
