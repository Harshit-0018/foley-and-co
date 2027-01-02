"""Phase 53 speech, timing and audio regressions."""
import audioop
import unittest
from unittest.mock import patch, AsyncMock

from phone_voice import SpeechWindow
from seat_audio import prepare_answers, exchange, under_voice
from seat_entry import repair_fragment
from seat_speech_timing import suite


class Speech(unittest.TestCase):
    def setUp(self):
        self.sample = b'AB'*9000 + bytes(6400) + b'CD'*10000

    def test_paused_correction_requires_open_marker_and_two_votes(self):
        with patch('seat_entry.PartialTranscript') as reader, patch('seat_entry.revision_vote') as vote:
            reader.return_value.feed.return_value = 'no actually pay'
            vote.side_effect = [('actually','stay'),('wait','stay')]
            self.assertFalse(repair_fragment(None,b'',self.sample,'no broken fragment',''))
            vote.side_effect = [('actually','stay')]*2
            self.assertEqual(repair_fragment(None,b'',self.sample,'no broken fragment',''),'stay')
            reader.return_value.feed.return_value = 'no actually'
            self.assertFalse(repair_fragment(None,b'',self.sample,'no broken fragment',''))

    def test_protected_words_and_continuous_speech_do_not_trigger_repair(self):
        with patch('seat_entry.PartialTranscript') as reader:
            for text in ('no go home','no never stay','no should i stay','no maybe','no record',
                         'no one?', 'no one | stay', 'no do not go'):
                self.assertFalse(repair_fragment(None,b'',self.sample,text,'go home'))
            self.assertFalse(repair_fragment(None,b'',b'AB'*20000,'no broken fragment',''))
            reader.assert_not_called()

    def test_short_retry_requires_a_positive_command(self):
        with patch('seat_entry.recognize_choice',return_value='do not go home'), patch('seat_rescue.decoder') as reader:
            self.assertFalse(repair_fragment(None,b'',b'AB'*19000,'no down',''))
            reader.assert_not_called()

    def test_late_marker_homophones_hold(self):
        from seat_entry import unfinished
        for phrase in ('the trade white','the train wade','take the train wide'):
            self.assertTrue(unfinished(phrase))
        self.assertFalse(unfinished('take the train wait stay'))

    def test_homophone_needs_agreement(self):
        with patch('seat_entry.PartialTranscript') as reader, patch('seat_rescue.decoder'), \
                patch('seat_rescue.read',side_effect=['go home','no down']):
            reader.return_value.feed.return_value = 'no known'
            self.assertFalse(repair_fragment(None,b'',self.sample,'no down','go home'))

    def test_quiet_tail_keeps_duration_and_resumed_speech(self):
        loud, faint = b'AB'*160, b'\x0a\0'*160
        middle = loud*65 + faint*10 + loud*12
        for enabled, pause in ((True,29),(False,21)):
            turns = list(SpeechWindow(phrase_grace=enabled).push(middle+bytes(320*pause)))
            self.assertEqual([kind for kind,_ in turns],['interrupt','utterance'])
            expected = loud*65 + faint*3 + bytes(320*7) + loud*12 if enabled else middle
            self.assertEqual(turns[-1][1],expected+bytes(320*pause))


class Mix(unittest.TestCase):
    def test_only_public_labels_are_cached_and_taps_are_dry(self):
        def voice(text):
            return b'\x00\x50'*16000
        prepare_answers(voice)
        self.assertEqual(len(voice.seat_labels),4)
        cue = b'\x00\x08'*8000
        for end in ('home','stay'):
            prefix,label = exchange(cue,True,(0,18,82),end)
            mixed = under_voice(prefix,len(cue),voice.seat_labels[label])
            self.assertEqual(mixed[:len(cue)],cue)
            self.assertLess(audioop.max(mixed,2),32767)
            self.assertGreater(audioop.rms(mixed[len(cue):len(cue)+2880],2),300)


class Timing(unittest.IsolatedAsyncioTestCase):
    async def test_extended_keeps_all_turns_and_fails_at_exactly_one_second(self):
        with patch('seat_speech_timing.run',new_callable=AsyncMock) as run, patch('builtins.print'):
            run.side_effect = [([400]*125,0)]*3 + [([400]*124+[1000],0)]
            with self.assertRaises(AssertionError):
                await suite(125)
            self.assertEqual([c.kwargs['concurrent'] for c in run.await_args_list],
                             [False,True,False,False])

    async def test_sustained_uses_three_callers_in_every_group(self):
        with patch('seat_speech_timing.run',new_callable=AsyncMock) as run, patch('builtins.print'):
            run.return_value = ([500]*125,0)
            await suite(125,sustained=True)
            self.assertEqual(len(run.await_args_list),4)
            for invocation in run.await_args_list:
                self.assertEqual(invocation.args,(125,))
                self.assertTrue(invocation.kwargs['concurrent'])


class Broadcast(unittest.TestCase):
    def test_broadcast_verb_keeps_scope_and_reason(self):
        from seat_dialogue import interpret
        self.assertEqual(interpret('go on air because people are listening'),
                         ('stay','people are listening'))
        self.assertEqual(interpret('go on the air actually go home'),('home',''))
        for phrase in ('do not go on air','should you go on air?', 'go on air or go home'):
            self.assertEqual(interpret(phrase),('',''))


class TimeQualifier(unittest.TestCase):
    def test_frame_shift_cannot_count_twice_or_overrule_competition(self):
        from seat_entry import longer_direction
        words = 'unclear speech tonight'
        answer = 'keep broadcasting tonight'
        with patch('seat_entry.recognize_choice') as vote:
            vote.side_effect = ['']*5+[answer,'','']
            self.assertFalse(longer_direction(None,bytes(32000),words))
            vote.side_effect = ['']*5+[answer,answer]
            self.assertEqual(longer_direction(None,bytes(32000),words),answer)
            vote.side_effect = ['']*4+['do not stay']
            self.assertFalse(longer_direction(None,bytes(32000),words))
