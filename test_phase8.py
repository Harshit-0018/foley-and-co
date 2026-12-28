"""Narrative, transcript and director checks without model dependencies."""
import unittest
from director import PLAYS, cue_line
from studio import Call
from test_studio import start, digit
from local_ai import story_line
from sound import measure


class Demo(unittest.TestCase):
    def setUp(self):
        self.call = Call(lambda line: bytes(320*len(line)))
        start(self.call)
        digit(self.call,'2')

    def test_genre_changes_meaning(self):
        facts = measure(self.call.cue)
        lines = [cue_line(g,facts) for g in PLAYS]
        self.assertEqual(len(set(lines)),5)
        self.assertTrue(all(line.startswith('Three beats.') for line in lines))

    def test_remix_round_trip(self):
        c = self.call
        lead, original = c.cue, c.info
        c.handle(dict(event='direction',streamSid=c.sid,text='comedy echo'))
        self.assertIn('jury of hens',c.info['lines'][1])
        self.assertEqual(c.director.effect,'echo')
        self.assertEqual(lead,c.cue)
        c.direct('undo')
        self.assertEqual(c.info,original)

    def test_caption_order(self):
        for g in PLAYS:
            self.call.direct(g)
            info=self.call.info
            self.assertLess(info['start']+info['duration'],info['response'])
            self.assertLess(info['response'],info['reveal'])

    def test_recall_does_not_change_take(self):
        c = self.call
        c.direct('space')
        line = c.info['lines'][1]
        takes = c.director.takes
        c.converse('What does my sound mean?')
        self.assertEqual(c.info['lines'],[line])
        self.assertEqual(c.director.takes,takes)
        c.direct('replay')
        self.assertEqual(c.info['lines'][1],line)

    def test_grammar(self):
        self.assertEqual(story_line("I couldn't see the mayor's eggs."),"I could not see the mayor's eggs.")


class DirectionQuality(unittest.TestCase):
    def writer(self,*outputs):
        from local_ai import Writer
        from unittest.mock import Mock
        import threading
        w=Writer.__new__(Writer)
        w.lock=threading.Lock()
        w.model=Mock()
        w.model.create_chat_completion.side_effect=[
            dict(choices=[dict(message=dict(content=content))]) for content in outputs]
        return w

    def test_instruction_is_not_dialogue(self):
        good='Try a handful of rice inside a box.'
        w=self.writer('When asked how, suggest a physical action the artist can try.',good)
        self.assertEqual(w.chat('',(), 'Can you help me?'),good)
        self.assertEqual(w.model.create_chat_completion.call_count,2)

    def test_missed_prop_falls_back(self):
        from conversation import Dialogue, RETRY
        w=self.writer('Listen for a distant rumble.','Imagine a velvet curtain.')
        d=Dialogue()
        self.assertEqual(d.reply(w,'How can I make the sound of rain?',''),(RETRY,False))
        self.assertFalse(d.turns)

    def test_first_prop_question_avoids_character_direction_and_filters_echo(self):
        good = 'Tilt a box of rice slowly to make rain.'
        w = self.writer('Teach the caller how to make rain with a box.', good)
        self.assertEqual(w.chat('No cue yet.', (), 'How can I make rain?'), good)
        self.assertEqual(w.model.create_chat_completion.call_count, 2)
        prompt = w.model.create_chat_completion.call_args.kwargs['messages'][0]['content']
        self.assertNotIn('When they are worried', prompt)
        self.assertIn('Felix', prompt)
