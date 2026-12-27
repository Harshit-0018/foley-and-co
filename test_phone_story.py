"""Exercise decoded lead cues and voice routing without a carrier or models."""
import unittest
from unittest.mock import Mock

from director import PLAYS
from phone_voice import respond
from rehearsal_stream import RehearsalStream
from studio import Call, WINDOW
from test_rhythm_parity import take
from test_studio import digit, feed, start


class PhoneStory(unittest.TestCase):
    def setUp(self):
        self.call = RehearsalStream(Call(lambda _: bytes(320))).call
        start(self.call)

    def record(self, times):
        digit(self.call, '1')
        feed(self.call, take(times).ljust(WINDOW, b'\0'))

    def say(self, words):
        listener = Mock()
        listener.transcribe.return_value = words
        return respond(self.call, listener, bytes(640))

    def test_lighthouse(self):
        self.record([150, 370, 980])
        original = self.call.cue
        self.say('Felix play line thirteen')
        self.assertIn('wait', self.call.info['lines'][1])
        self.say('answer the call')
        self.assertIn('footsteps', self.call.info['lines'][0])
        self.say('trace it')
        self.assertIn('shadows', self.call.info['lines'][0])
        digit(self.call,'3')
        self.assertIn('shadows', self.call.info['lines'][2])
        self.assertEqual(original,self.call.cue)
        digit(self.call,'0')
        self.assertFalse(self.call.custom)
        self.assertFalse(self.call.cue)

    def test_lighthouse_without_microphone(self):
        self.say('line 13')
        self.assertEqual(self.call.source, 'studio')
        self.say('trace')
        self.assertIn('tin can', self.call.info['lines'][0])
        self.assertFalse(self.call.snapshot()['generated'])

    def test_recast_that_survives_interruption(self):
        self.record([150, 370, 980])
        cue = self.call.cue
        self.assertEqual(self.call.info['lines'][2], PLAYS['mystery'].endings[1])
        events = self.say('Felix wait, make it a courtroom!')
        self.assertEqual(events[0]['event'], 'clear')
        self.assertIn('gavel', self.call.info['lines'][1])
        self.assertEqual(self.call.info['lines'][2], PLAYS['comedy'].endings[1])
        self.say('turn my knocks into a launch code')
        self.assertIn('launch code', self.call.info['lines'][1])
        self.assertEqual(self.call.cue, cue)
        self.say('how did I do?')
        self.assertIn('third', self.call.info['lines'][0])

    def test_retake_override_and_erase(self):
        self.record([200, 400, 850])
        digit(self.call, '9')
        digit(self.call, '3')
        self.assertEqual(self.call.director.ending, 0)
        self.record([100, 300, 990])
        self.assertEqual(self.call.director.ending, 1)
        self.record([100, 870, 1100])
        self.assertEqual(self.call.director.ending, 0)
        self.record([100, 600])
        self.assertEqual(self.call.rhythm, 'unclear')
        self.assertNotIn('Three', self.call.info['lines'][1])
        digit(self.call, '0')
        self.assertIsNone(self.call.rhythm)
        self.assertFalse(self.call.cue)
        self.say('gavel')
        self.assertIn('record', self.call.info['lines'][0])

    def test_stock_and_quiet_retry_clear_timing(self):
        self.record([200, 400, 850])
        digit(self.call, '2')
        self.assertIsNone(self.call.rhythm)
        self.assertEqual(self.call.director.ending, 0)
        self.record([200, 400, 850])
        self.record([])
        self.assertFalse(self.call.cue)
        self.assertIsNone(self.call.rhythm)

    def test_local_manual_mode_keeps_its_ending(self):
        self.call = Call(lambda _: bytes(320))
        start(self.call)
        self.record([200, 400, 850])
        self.assertEqual(self.call.director.ending, 0)
