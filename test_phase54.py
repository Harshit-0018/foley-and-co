"""Playback, recognition and conversation safeguards for the offline Seat line."""
import unittest
from unittest.mock import patch

from phone_voice import SpeechWindow
from seat_entry import bridge_dropout, repair_fragment, unfinished
from seat_stress_check import line
from test_phase46 import speak


class Dropout(unittest.TestCase):
    def test_only_one_full_frame_surrounded_by_voice(self):
        loud = b'AB'*320
        gap = bytes(320)
        original = loud + gap + loud + gap*20
        self.assertEqual(bridge_dropout(original),loud*2+gap*20)
        for sample in (gap+loud,loud+gap,loud+gap*2+loud,loud+gap+loud+gap+loud,
                       loud+gap+b'\x03\0'*160+loud,loud+bytes(318)+loud, loud+bytes(322)+loud):
            self.assertEqual(bridge_dropout(sample),sample)

    def test_zero_bytes_at_frame_edges(self):
        left = b'BA'*241+b'X\0'
        right = b'\0B'+b'CD'*240
        audio = left+bytes(320)+right
        self.assertEqual(bridge_dropout(audio),left+right)

    def test_verification_needs_two_matching_directions(self):
        left,right = b'AB'*4000,b'CD'*5000
        audio = left+bytes(320)+right
        with patch('seat_rescue.decoder'), patch('seat_rescue.read') as read:
            read.side_effect = ['go home','no one']
            self.assertFalse(repair_fragment(None,audio,left+bytes(640)+right,'no one','go home'))
            self.assertEqual(read.call_count,2)
            self.assertEqual(read.call_args.args[1],left+right)

    def test_short_tail_preserves_endpoint_and_resumed_word(self):
        loud,quiet = b'AB'*160,b'\x08\0'*160
        stream = SpeechWindow(phrase_grace=True)
        sample = loud*30+quiet*9+loud*4+quiet*21
        events = list(stream.push(sample))
        self.assertEqual([kind for kind,_ in events],['interrupt','utterance'])
        self.assertEqual(events[-1][1],loud*30+quiet*5+bytes(320*4)+loud*4+quiet*5+bytes(320*16))
        self.assertEqual(stream.endpoint_ms,420)


class Conversation(unittest.TestCase):
    def test_incomplete_change_of_mind(self):
        for phrase in ("the train like","take the train like","go home wait","stay on air like"):
            self.assertTrue(unfinished(phrase))
        self.assertFalse(unfinished("go home wait stay on air"))

    def test_unexpected_requests_keep_the_confirmed_take(self):
        call = line(0).call
        self.addCleanup(call.close)
        speak(call,'go home because dinner is ready')
        before = call.seat, call.cue, call.custom
        requests = {
            'five for home': ("I can't hear you",'I cannot hear you','You are breaking up',
                              'I missed the question','The line is breaking up','Can we use the keypad?'),
            'press pound': ('Can we pause?','Can I stop listening?','How can I mute?',
                            'Please stop listening','Are you still listening?','How do I turn off the microphone?'),
            'zero erases': ('Can I start again?','I made a mistake','I messed up',
                            'How do I redo my sound?','How can I erase everything?','Can I try another sound?'),
            'home ending': ('What if we do both?','You decide','Flip a coin','Surprise me',
                            'You choose for me','Can I hear both endings?'),
            'press three': ('Can I hear my sound again?','How do I replay it?','Was that me?',
                            'Whose sound was that?','Can I hear that again?','What did I record?'),
        }
        for expected,phrases in requests.items():
            for phrase in phrases:
                with self.subTest(phrase=phrase):
                    self.assertIn(expected,speak(call,phrase))
                    self.assertEqual((call.seat,call.cue,call.custom),before)
                    self.assertNotEqual(call.state,'recording')

    def test_keep_provenance_and_choice_open(self):
        call = line(0).call
        self.addCleanup(call.close)
        call.source = 'studio'
        self.assertIn('studio knocks',speak(call,'Was that my sound?'))
        self.assertIn("haven't picked",speak(call,'You decide'))
        self.assertFalse(call.seat.choice)
        call.cue = b''
        self.assertIn('one records',speak(call,'I missed that'))


class Repeatability(unittest.TestCase):
    def test_failed_round_is_not_replaced_or_ignored(self):
        import subprocess
        from seat_load_check import run_streak
        probe = ['seat_speech_timing.py','--sustained']
        with patch('seat_load_check.run') as run, patch('builtins.print'):
            run.side_effect = [None,subprocess.CalledProcessError(1,probe),None]
            with self.assertRaisesRegex(SystemExit,'Failed sustained runs .2.'):
                run_streak(probe,19,balanced=True)
            self.assertEqual(run.call_count,3)
            for invocation in run.call_args_list:
                self.assertEqual(invocation.args,(probe,19))
                self.assertEqual(invocation.kwargs,{'balanced':True})

    def test_perfect_score_excludes_recoveries_and_checks_controls(self):
        from collections import Counter
        from seat_speech_matrix import check_scores
        counts = Counter(correct=239, recovered=1, held=80)
        corrections = Counter(correct=40)
        check_scores(counts,corrections,20,strict=True)
        with self.assertRaises(SystemExit):
            check_scores(counts,corrections,20,perfect=True)
        counts.update(correct=1,recovered=-1)
        check_scores(counts,corrections,20,perfect=True)
        counts['held'] -= 1
        with self.assertRaises(SystemExit):
            check_scores(counts,corrections,20,perfect=True)
