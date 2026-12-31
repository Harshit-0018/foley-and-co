"""Independent voice recovery must not turn a veto into a direction."""
from unittest import TestCase
from unittest.mock import patch
from seat_entry import ROOM_GRAMMAR, COMMANDS, EXTENDED, REVISIONS
from seat_rescue import recover, suppress_noise


def rescue(text='unclear', narrow='', tail=False):
    return recover(bytes(32000),text,narrow,tail,ROOM_GRAMMAR,COMMANDS+EXTENDED,REVISIONS)


class Recovery(TestCase):
    @patch('seat_rescue.decoder')
    def test_skip_clean_directions_vetoes_and_incomplete_corrections(self, decoder):
        for words in ('go home','go home because Nell needs you','stay actually go home',
                      'maybe stay','do not stay','never go home',"can't you take the train",
                      'if i go home','should you stay','go home or stay','turn the radio off',
                      'record my take','erase it','stop','go home wait','stay hang on',
                      'tell me why','why go home','home?','stay on air?',''):
            self.assertFalse(rescue(words),words)
        self.assertFalse(rescue('air','stay on air'))
        decoder.assert_not_called()

    @patch('seat_rescue.decoder')
    @patch('seat_rescue.read')
    def test_agreement_is_required(self, read, decoder):
        for results in (['go home','stay on air'],['go home','','',''],['stay','stay'],
                        ['maybe go home','go home'],['you should','you should'],
                        ['keep the radio off','keep the radio on']):
            read.side_effect = results
            self.assertFalse(rescue(),results)
        read.side_effect = ['head back home','','head back home']
        self.assertEqual(rescue(),'head back home')
        read.side_effect = ['stay on air','stay on air']
        self.assertFalse(rescue('something home'))

    @patch('seat_rescue.decoder')
    @patch('seat_rescue.read')
    def test_unexplained_tail_needs_a_complete_revision(self, read, decoder):
        read.return_value = 'go home'
        self.assertFalse(rescue('unclear','go home',True))
        read.return_value = 'go home wait stay'
        self.assertEqual(rescue('unclear','go home',True),'go home wait stay')

    def test_without_native_model_or_with_failed_decode(self):
        for failure in (ImportError(),OSError(),ValueError(),RuntimeError()):
            with patch('seat_rescue.decoder',side_effect=failure):
                self.assertFalse(rescue())

    def test_noise_filter_preserves_length_and_silence(self):
        for signal in (bytes(16000), b'\x10\x05'*8000+bytes(8000)):
            self.assertEqual(len(suppress_noise(signal)),len(signal))
        self.assertEqual(suppress_noise(bytes(16000)),bytes(16000))


class CpuPlacement(TestCase):
    @patch('seat_load_check.time.sleep')
    @patch('seat_load_check.os.sched_setaffinity')
    @patch('seat_load_check.os.sched_getaffinity',return_value={0,2,4,6,8})
    @patch('seat_load_check.cpu_sample')
    def test_rank_deltas_and_pin_once(self,sample,allowed,pin,sleep):
        from seat_load_check import select_four
        sample.side_effect = [{c:(1000,c*10) for c in allowed.return_value},
                              {c:(1100,c*10+(20 if c==0 else 1)) for c in allowed.return_value}]
        select_four()
        pin.assert_called_once_with(0,[2,4,6,8])


class PublicAudio(TestCase):
    def test_warm_only_fixed_lines(self):
        from studio import Call, WELCOME, warm_studio
        lines = []

        def voice(line):
            lines.append(line)
            return bytes(1600)

        render = warm_studio(voice)
        self.assertEqual(len(lines),4)
        for _ in range(2):
            call = Call(voice=render)
            self.addCleanup(call.close)
            call.narrate(WELCOME)
            call.direct('stock')
            call.narrate('A private sentence for this take.')
            call.erase()
            self.assertFalse(call._audio)
        self.assertEqual(len(lines),6)
        self.assertEqual(lines[-2:],['A private sentence for this take.']*2)
