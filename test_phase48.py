"""Spontaneous directions, conversational continuity and acoustic safeguards."""
import audioop
import unittest
from unittest.mock import patch
from seat_dialogue import interpret
from seat_entry import SeatDecoder, room_command, trailing_voice
from seat_stress_check import line
from test_phase46 import speak


class NaturalConversation(unittest.TestCase):
    def test_hundred_directions(self):
        for lead in ('Well, honestly', 'You know what', 'Okay, um, Felix', 'To be honest',
                     'Look, I reckon', 'So, my gut says', 'All right, go ahead and',
                     'Listen, I really want you to', 'Hey Felix, uh', 'Right, I say'):
            for choice, commands in (
                ('home', ('catch your train', 'go see your sister', 'get on board',
                          'head back home', 'take the last train')),
                ('stay', ('keep talking', 'finish your shift', 'keep the radio on',
                          'stay with your listeners', 'keep broadcasting'))):
                for command in commands:
                    with self.subTest(lead=lead, command=command):
                        self.assertEqual(interpret(lead+', '+command), (choice,''))

    def test_revisions_and_vetoes(self):
        for marker in ('hang on', 'let me rephrase', 'sorry I meant', 'no sorry',
                       'I take that back', 'on second thought'):
            for first, second, target in (('go home','stay on air','stay'),
                                          ('stay','catch the last train','home')):
                base = first+', '+marker+', um, '
                self.assertEqual(interpret(base+second+' because she needs you'),
                                 (target,'she needs you'))
                for invalid in ('', 'maybe ', 'do not ', 'what if you ', 'never '):
                    self.assertEqual(interpret(base+(invalid+second if invalid else '')), ('',''))

    def test_followups_leave_the_cut_intact(self):
        call = line(0).call
        self.addCleanup(call.close)
        speak(call,'Honestly, go home because she saved a plate')
        for direction, concept in (('home','listening alone'),('stay','eleven years')):
            before = call.seat
            self.assertEqual(before.choice,direction)
            for question, part in (('What if I pick the other one?',concept),
                                   ('Do you remember why?',before.line.lower()),
                                   ('What happens if I change my mind?',direction+' ending'),
                                   ("I'm torn",'take this slowly|we have time')):
                call.info = {}
                self.assertRegex(speak(call,question),part)
                self.assertEqual(call.seat,before)
                self.assertNotEqual(call.state,'recording')
            speak(call,'Go home, hang on, stay on air because listeners need you')

    def test_partial_resampling_matches_batch_after_speculation(self):
        decoder = SeatDecoder(object())
        first = bytes(range(256))*10 + bytes(960)
        for audio, padding in ((first[:640],0), (first,12), (first+b'abc'*200,0),
                               (first+bytes(6400),0), (first[:320],5)):
            full = audioop.ratecv(audio+bytes(padding*320),2,1,8000,16000,None)[0]
            self.assertEqual(decoder.resample(audio,padding),full)

    def test_unmatched_speech_after_a_word(self):
        quiet = bytes(32000)
        voice = b'\x00\x20'*3200
        self.assertFalse(trailing_voice(quiet+voice,1.1))
        self.assertFalse(trailing_voice(voice+quiet,0.2))
        self.assertTrue(trailing_voice(voice+quiet+voice,.2))

    @patch('seat_entry.recognize_choice')
    def test_two_complete_readings_and_no_veto(self, decode):
        for refusal in ('maybe stay', "don't go", 'if you stay', 'why go home', 'record',
                        'go home or stay', 'help me', 'stop', 'erase this', 'stay?'):
            self.assertFalse(room_command(None,bytes(44000),refusal,''))
        decode.assert_not_called()
        decode.side_effect = ['finish your shift','head back home']
        self.assertFalse(room_command(None,bytes(44000),'unclear',''))
        decode.side_effect = ['finish your shift']*2
        self.assertEqual(room_command(None,bytes(44000),'unclear',''),'finish your shift')
