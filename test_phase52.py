"""Guard against recovering a question, dropping a late correction or clipping a cue."""
import unittest
from unittest.mock import patch
from seat_entry import unclear_phrase, TRAIN, SeatDecoder, corroborated, unfinished, longer_direction
from seat_audio import exchange, synth, BELL, CLICK
from seat_stress_check import line
from speech import Listener


class Recovery(unittest.TestCase):
    def test_refusals_and_questions_stay_out_of_recovery(self):
        with patch('seat_entry.PartialTranscript') as transcript, patch('seat_entry.recognize_choice') as choice:
            for words in ("can't you catch the last train", "can't you last dream?", 'never catch the last train',
                          'do not go home', 'if you finish the show', 'what if we go home',
                          'should you stay','maybe catch your train','no one','no down'):
                self.assertFalse(unclear_phrase(None,bytes(32000),words),words)
            choice.assert_not_called()
            transcript.assert_not_called()

    def test_broken_lead_needs_independent_verb_and_two_matches(self):
        audio = bytes(32000)
        with patch('seat_entry.PartialTranscript') as transcript, patch('seat_rescue.decoder'), \
             patch('seat_rescue.read') as read:
            transcript.return_value.feed.return_value = "can't you last dream"
            self.assertFalse(unclear_phrase(None,audio,"can't you last dream"))
            read.assert_not_called()
            transcript.return_value.feed.return_value = 'catch your last rain'
            read.side_effect = [TRAIN, 'do not '+TRAIN]
            self.assertFalse(unclear_phrase(None,audio,"can't you last dream"))
            read.side_effect = [TRAIN, TRAIN]
            self.assertEqual(unclear_phrase(None,audio,"can't you last dream"),TRAIN)

    def test_conditional_fragment_requires_agreement(self):
        with patch('seat_entry.recognize_choice') as vote,patch('seat_rescue.decoder'),patch('seat_rescue.read') as read:
            vote.side_effect=['finish the show','take the train']
            self.assertFalse(unclear_phrase(None,bytes(20000),'and if the hill'))
            read.assert_not_called()
            vote.side_effect=['finish the show']*2
            read.return_value = 'should you'
            self.assertFalse(unclear_phrase(None,bytes(20000),'and if the hill'))

    def test_missing_marker_requires_open_and_full_confirmation(self):
        audio = bytes(32000)
        with patch('seat_entry.PartialTranscript') as transcript, patch('seat_entry.corroborated') as check:
            transcript.return_value.feed.return_value = 'he can go down'
            self.assertFalse(unclear_phrase(None,audio,'hey i can only go down'))
            check.assert_not_called()
            transcript.return_value.feed.return_value = 'he actually go down'
            check.return_value = 'stay actually go home'
            self.assertEqual(unclear_phrase(None,audio,'hey i can only go down'),check.return_value)
            check.assert_called_once()
            check.reset_mock()
            for words in ('can you go down', 'i can never go down','hey i can only go down?'):
                self.assertFalse(unclear_phrase(None,audio,words))
            check.assert_not_called()

    def test_empty_result_can_retry_but_competing_speech_cannot(self):
        expected = 'stay on air because people are listening'
        with patch('seat_rescue.decoder'), patch('seat_rescue.read') as read:
            read.side_effect = ['',expected,expected]
            self.assertEqual(corroborated(bytes(40000),(expected,),(expected,)),expected)
            read.side_effect = ['never stay']
            self.assertFalse(corroborated(bytes(40000),(expected,),(expected,)))

    def test_pace_variants_must_keep_time_qualifier(self):
        with patch('seat_entry.recognize_choice') as vote:
            words = 'people coughing tonight'
            vote.side_effect = ['']*4+['keep broadcasting tonight']*2
            self.assertEqual(longer_direction(None,bytes(32000),words),'keep broadcasting tonight')
            vote.side_effect = ['']*4+['please keep broadcasting']
            self.assertFalse(longer_direction(None,bytes(32000),words))
        for fragment in ('that you stay here','and you catch the like dream','should you catch the last train'):
            self.assertTrue(unfinished(fragment))

    def test_complete_final_effect_and_fixed_voice_gap(self):
        for choice, sound in [('stay',CLICK),('home',BELL)]:
            beats = (0,20,60)
            pcm = synth(beats,choice)
            self.assertEqual(len(pcm),beats[-1]*160+len(sound[0]))
            self.assertTrue(exchange(bytes(320),True,beats,choice)[0].endswith(pcm+bytes(1920)))


class WarmTurn(unittest.IsolatedAsyncioTestCase):
    async def test_warm_reader_can_predict_but_never_commit(self):
        link = line(0)
        self.addCleanup(link.call.close)
        link.listener = Listener.__new__(Listener)
        link.listener.model = object()
        link.partial = SeatDecoder(link.listener.model)
        link.partial.reader = object()
        before = link.call.seat
        flags = []

        async def observe(action,pcm,predict):
            flags.append(predict)

        link.run_native = observe
        for n in (2,3):
            link.progress([b'AB'*160]*110+[bytes(320)]*n, 29-n)
            await link.feeding
        self.assertEqual(flags,[False,True])
        self.assertEqual(before,link.call.seat)
        self.assertIsNone(link.call.pending)
