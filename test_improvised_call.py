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

    def test_retake_memory_and_erase(self):
        self.say('improvise a submarine')
        outcomes = [self.call.custom[-1]]
        for _ in range(5):
            self.say('another take')
            outcomes.append(self.call.custom[-1])
        self.assertEqual(len(set(outcomes)), 6)
        self.assertEqual(len(self.call.pitches), 5)
        self.say('undo')
        self.assertEqual(self.call.custom[-1], outcomes[-2])
        self.say('replay')
        self.assertEqual(self.call.custom[-1], outcomes[-2])
        digit(self.call, '0')
        self.assertFalse(self.call.pitches)

    def test_new_cue_changes_consequence_and_drops_old_pitch(self):
        self.say('improvise a submarine')
        self.assertIn('hatch', self.call.custom[1])
        digit(self.call, '1')
        feed(self.call, take([200, 450, 700]).ljust(WINDOW, b'\0'))
        self.assertFalse(self.call.pitches)
        self.say('improvise a submarine')
        self.assertIn('lifeboat', self.call.custom[1])

    def test_short_writer_and_failed_turn(self):
        class Short:
            def payoff(self, note, row, beat, recent):
                if recent:
                    raise RuntimeError()
                return 'The baker folds a map into the dough.'
        self.call.writer = Short()
        self.say('improvise a bakery on a glacier')
        self.assertEqual(self.call.info['source'], 'AI + cue')
        kept = self.call.custom
        self.say('another take')
        self.assertEqual(self.call.custom, kept)
        self.assertTrue(self.call.info['fallback'])

    def test_narrow_telephone_transcription_repairs(self):
        self.say('in provide the submarine rescue')
        original = self.call.custom
        self.assertIn('submarine', original[0])
        self.say('in provide the midnight drain')
        self.assertIn('express', self.call.custom[0])
        self.say('previous cake')
        self.assertEqual(self.call.custom, original)
        self.say('forest secret')
        self.assertIn('tree', self.call.custom[0])
        self.say('in provide erase')
        self.assertTrue(self.call.cue)

    def test_prop_follows_a_new_setting_without_changing_audio(self):
        original = self.call.cue
        self.say('improvise a submarine with a compass')
        self.assertIn('compass', self.call.custom[0])
        self.say('keep the compass, switch to a midnight train')
        self.assertIn('express', self.call.custom[0])
        self.assertIn('compass', self.call.custom[1])
        self.assertEqual(original, self.call.cue)
        self.say('another take')
        self.assertIn('compass', self.call.custom[0])
        self.say('undo')
        self.assertIn('compass', self.call.custom[0])
        digit(self.call, '0')
        self.assertFalse(self.call.pitches)
