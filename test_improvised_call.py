import unittest
from unittest.mock import Mock
from phone_voice import respond
from rehearsal_stream import RehearsalStream
from studio import Call, WINDOW
from test_rhythm_parity import take
from test_studio import start, feed, digit


class ImprovisedCall(unittest.TestCase):
    def setUp(self):
        self.call = RehearsalStream(Call(lambda _: bytes(320))).call
        start(self.call)
        digit(self.call, '1')
        feed(self.call, take([200, 400, 1000]).ljust(WINDOW, b'\0'))

    def say(self, words):
        return respond(self.call, Mock(transcribe=Mock(return_value=words)), bytes(640))

    def test_location_without_model_or_after_failure(self):
        for writer in (None, Mock()):
            if writer:
                writer.story.side_effect = RuntimeError()
            self.call.writer = writer
            self.say('Wait, make this a scene inside a submarine')
            self.assertTrue(self.call.snapshot()['adapted'])
            self.assertIn('submarine',self.call.info['lines'][0])
            self.assertIn('password',self.call.info['lines'][1])
            self.say('undo')
            self.assertFalse(self.call.custom)

    def test_full_writer_gets_timing_and_can_be_interrupted(self):
        c = self.call
        original = c.cue
        c.writer = Mock()
        result = ('The submarine dives.', 'Three beats echo.', 'A whale answers.')
        c.writer.story.return_value = result
        events = self.say('improvise a submarine')
        self.assertEqual(events[0]['event'],'clear')
        self.assertIn('pause',c.writer.story.call_args.args[2])
        self.assertEqual(c.info['lines'], result)
        self.assertTrue(c.snapshot()['generated'])
        self.say('replay')
        self.assertEqual(c.cue, original)
        self.assertEqual(c.info['lines'], result)
        self.say('undo')
        self.assertFalse(c.custom)
        digit(c,'0')
        self.assertFalse(c.cue or c.history)
