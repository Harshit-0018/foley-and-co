from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import Mock

from local_ai import check, clean
from studio import Call
from test_studio import digit, start

LINE = 'A small owl delivered my missing key.'


class LocalAI(TestCase):
    def setUp(self):
        self.model = Mock(return_value=LINE)
        self.call = Call(lambda _: bytes(320),writer=self.model)
        start(self.call)
        digit(self.call,'2')

    def ask(self):
        return self.call.handle(dict(streamSid='local',event='improvise',text='an owl'))

    def test_replay_preserves_take(self):
        events = self.ask()
        self.assertEqual(self.call.info['lines'][-1],LINE)
        self.assertEqual(events[1:-1],digit(self.call,'3')[1:-1])
        self.model.assert_called_once()
        self.assertTrue(self.call.snapshot()['generated'])

    def test_undo(self):
        self.ask()
        self.call.direct('undo')
        self.assertFalse(self.call.custom)
        self.assertTrue(self.call.cue)

    def test_clear(self):
        self.ask()
        digit(self.call,'0')
        self.assertFalse(self.call.custom or self.call.history or self.call.cue)
        self.ask()
        self.model.assert_called_once()

    def test_spoken_direction(self):
        self.call.handle(dict(event='direction',streamSid='local',text='Improvise a silver bell'))
        self.assertEqual(self.model.call_args.args[-1], 'a silver bell')
        self.assertEqual(self.call.custom, LINE)

    def test_missing_model(self):
        self.call.writer = None
        self.ask()
        self.assertTrue(self.call.info['fallback'])
        self.assertFalse(self.call.snapshot()['generated'])

    def test_error_recovery(self):
        self.model.side_effect = RuntimeError('Model unavailable')
        self.ask()
        self.assertTrue(self.call.info['fallback'])
        self.assertTrue(self.call.cue)

    def test_prose_filter(self):
        for line in ['bad:filter','<script>alert(1)</script>', 'a '*99, 'Sure, here is your story.']:
            self.assertIsNone(clean(line))
        self.assertEqual(clean(LINE),LINE)

    def test_invalid_checksum(self):
        with TemporaryDirectory() as folder:
            blob = Path(folder)/'fake.gguf'
            blob.write_bytes(b'wrong')
            with self.assertRaises(ValueError):
                check(blob)

    def test_direction_limit(self):
        with self.assertRaises(ValueError):
            self.call.improvise('x'*161)
        self.model.assert_not_called()
