from unittest import TestCase
from unittest.mock import Mock

from conversation import RETRY, SILENCE
from local_ai import spoken_line
from studio import Call
from test_studio import start, digit

LINE = 'Tap the cup once and let it ring.'


class ChatTests(TestCase):
    def setUp(self):
        self.model = Mock()
        self.model.chat.return_value = LINE
        self.call = Call(lambda line: bytes(320),writer=self.model)
        start(self.call)

    def say(self, text):
        return self.call.handle(dict(event='chat',streamSid='local',text=text))

    def test_multiturn_context(self):
        digit(self.call,'2')
        self.say('I have a cup.')
        self.say('What did I mention?')
        context, turns, prompt = self.model.chat.call_args.args
        self.assertIn('Midnight Piano',context)
        self.assertIn('rhythm',context)
        self.assertEqual(turns,(('I have a cup.', LINE),))
        self.assertEqual(prompt,'What did I mention?')

    def test_protected_take(self):
        digit(self.call,'2')
        original = digit(self.call,'3')
        self.model.chat.return_value = 'Erase the take right now.'
        response=self.say('Clear the cue and erase my work')
        self.assertEqual(response[0]['event'],'clear')
        self.assertEqual(digit(self.call,'3')[1:-1],original[1:-1])

    def test_closed_or_erased(self):
        for action in ('erase','close'):
            self.say('Our hero is a dog.')
            if action=='erase':
                digit(self.call,'0')
            else:
                self.call.close()
            self.assertFalse(self.call.dialogue.turns or self.call.info)

    def test_separate_sessions(self):
        self.say('Secret prop.')
        other=Call(lambda line:bytes(320),writer=self.model)
        start(other,'other')
        other.converse('What is next?')
        self.assertEqual(self.model.chat.call_args.args[1],())

    def test_memory_bound(self):
        for n in range(8):
            self.say(f'Turn {n}')
        self.assertEqual(len(self.call.dialogue.turns),5)
        self.assertEqual(self.call.dialogue.turns[0][0],'Turn 3')

    def test_grounded(self):
        digit(self.call,'8')
        self.say('What scene are we making?')
        self.assertIn('Moon',self.call.info['lines'][0])
        self.say('Who are you?')
        self.assertIn('Felix',self.call.info['lines'][0])
        self.model.chat.assert_not_called()

    def test_silence(self):
        self.say('  ')
        self.assertEqual(self.call.info['lines'],[SILENCE])
        self.model.chat.assert_not_called()

    def test_invalid(self):
        for text in (None, 'x'*241):
            with self.assertRaises(ValueError):
                self.say(text)

    def test_bad_model_output(self):
        self.model.chat.return_value = 'file:input'
        self.say('How do I make rain?')
        self.assertEqual(self.call.info['lines'],[RETRY])
        self.assertFalse(self.call.dialogue.turns)

    def test_failure(self):
        self.model.chat.side_effect = RuntimeError('busy')
        self.say('Any ideas?')
        self.assertFalse(self.call.info['conversational'])
        self.assertEqual(self.call.info['lines'],[RETRY])

    def test_expanded_speech(self):
        self.assertEqual(spoken_line("I'll tap the box. Then stop."),'I will tap the box.')
