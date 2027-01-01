"""Whole-utterance agreement, ambiguous switches and prediction lifetime."""
import unittest
from unittest.mock import patch

from seat_dialogue import interpret
from seat_entry import SeatDecoder, longer_direction, SWITCHES, QUALIFIED, ALTERNATIVES


class Directions(unittest.TestCase):
    def setUp(self):
        self.audio = bytes(32000)
        self.read = self.enterContext(patch('seat_entry.recognize_choice'))

    def resolve(self, text='they heard the train'):
        return longer_direction(None,self.audio,text)

    def test_complete_commands_and_control_grammar(self):
        for words in QUALIFIED+SWITCHES:
            with self.subTest(words=words):
                self.assertTrue(interpret(words)[0])
                self.read.return_value = words
                self.assertEqual(self.resolve(),words)
        for words in ALTERNATIVES:
            self.read.return_value = words
            self.assertFalse(self.resolve())

    def test_require_consensus_and_consistent_replacement(self):
        home = 'stay wait take the train'
        stay = 'take the train wait stay on air'
        for results in ([home,stay], [stay,'','',''], ['maybe stay'], ['stay or take the train']):
            self.read.side_effect = results
            self.assertFalse(self.resolve())
        self.read.side_effect = ['', '', home, home]
        self.assertEqual(self.resolve(), home)
        self.read.side_effect = None
        self.read.return_value = stay
        self.assertFalse(self.resolve('they wait go home'))
        self.assertFalse(self.resolve('they actually take the train'))

    def test_vetoes_and_grounded_speech_bypass_recovery(self):
        for words in ('please do not stay here', 'should i take the train', 'stay or take the train',
                      'stay on air because people need you', 'go home family needs you',
                      'tell me about the train', 'go home wait', 'stay here maybe', 'please stop now',
                      'can i erase that', 'record my sound', 'take the train?', 'stay on air'):
            self.assertFalse(self.resolve(words),words)
        self.read.assert_not_called()

    def test_prediction_cannot_commit_or_survive_a_resumed_sentence(self):
        with patch('seat_entry.PartialTranscript') as factory, \
             patch('seat_entry.recognize_choice',return_value=''), \
             patch('seat_entry.check_sentence',return_value='stay here tonight') as repair:
            decoder = SeatDecoder(object())
            factory.return_value.feed.return_value = 'they here tonight'
            audio = b'AB'*15000
            pcm = decoder.resample(audio,10)
            decoder.advance(pcm,True)
            repair.assert_called_once_with(decoder.model,audio+bytes(3200),'they here tonight',None)
            self.assertEqual(decoder.prepared,'stay here tonight')
            self.assertEqual(decoder.finish(pcm),('they here tonight',''))
            decoder.advance(decoder.resample(audio+b'CD'*5000),False)
            self.assertIsNone(decoder.prepared)
            self.assertIsNone(decoder.expected)

    def test_question_fragment_and_unfinished_switch(self):
        from seat_entry import unfinished
        for words in ('should we finish the show','we finish the shop','the train white',
                      'go home weight','stay on air wait','catch the train actually'):
            self.assertTrue(unfinished(words))
        for words in ('we need to talk','take the train wait stay','stay here tonight'):
            self.assertFalse(unfinished(words))
