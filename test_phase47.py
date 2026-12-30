"""Checks for correction boundaries and refusal handling in the Seat recognizer."""
import unittest
from unittest.mock import patch
from seat_dialogue import interpret
from seat_entry import compact_pause, replacement, second_opinion


def transcript(text):
    return [dict(word=w, conf=.96) for w in text.split()]


class CorrectionTests(unittest.TestCase):
    def setUp(self):
        self.pcm = b'\x01\x00'*32000

    def test_change_of_mind_requires_a_complete_final_command(self):
        for marker in ('actually','scratch that','make that','wait','i mean'):
            for first,last,choice in (('go home','stay','stay'),('stay on air','go home','home')):
                words = f'{first} {marker} {last}'
                self.assertEqual(interpret(words),(choice,''))
                self.assertEqual(replacement(transcript(words)),(marker,last))
                for tail in ('','do not '+last,'maybe '+last,'[unk] '+last,last+' or '+first):
                    self.assertIsNone(replacement(transcript(f'{first} {marker} {tail}')))
        self.assertEqual(interpret('stay, actually go home, wait, stay on air'),('stay',''))

    def test_low_confidence_marker_or_suffix_is_not_enough(self):
        for i in (1,2,3):
            words = transcript('stay actually go home')
            words[i]['conf'] = .48
            self.assertIsNone(replacement(words))

    def test_two_reads_must_agree_on_both_marker_and_direction(self):
        with patch('seat_entry.revision_vote') as vote:
            for other in (None, ('actually','stay'), ('wait','go home'), ('actually','go home')):
                vote.side_effect = [('actually','go home'),other]
                result = second_opinion(None,self.pcm,'they actually go home','')
                self.assertEqual(result,'go home' if other==('actually','go home') else '')
            vote.side_effect = [('actually','stay')]*2
            self.assertEqual(second_opinion(None,self.pcm,'they actually go home',''),'')

    def test_controls_and_explicit_refusals_veto_additional_recognition(self):
        with patch('seat_entry.revision_vote') as vote, patch('seat_entry.recognize_choice') as search:
            for text in ('do not stay', 'do not go home', 'not actually stay', 'go home or stay',
                         'actually maybe stay','home actually no stay','wait never go home',
                         'should you go home','if you stay','go home if she calls','what if I stay',
                         'cancel that','please repeat','hold on because my sister called','record','erase','help',
                         'never mind','why stay','could you stay','should I stay','maybe stay'):
                self.assertEqual(second_opinion(None,self.pcm,text,''),'',text)
            self.assertFalse(second_opinion(None,self.pcm,'unclear','do not stay'))
            vote.assert_not_called()
            search.assert_not_called()

    def test_pause_keeps_sample_boundaries(self):
        first = b'\x01\x00'*1600
        last = b'\x00\x03'*1600
        for silence,expected in ((320,320),(3200,960),(7040,960)):
            self.assertEqual(compact_pause(first+bytes(silence)+last+bytes(6800)),
                             first+bytes(expected)+last+bytes(9600))

    def test_polite_fragments_need_confirmation(self):
        with patch('seat_entry.recognize_choice') as search:
            for other in ('please go home','maybe stay','please stay'):
                search.side_effect = ['please stay',other]
                self.assertEqual(second_opinion(None,self.pcm,'please they',''),
                                 other if other=='please stay' else '')
