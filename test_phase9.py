"""Offline checks for the phone admission policy and script editor."""
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import Mock,patch
from concurrent.futures import ThreadPoolExecutor

from director import PLAYS
from studio import Call
from test_studio import start,digit
from story_editor import fits,studio_scene,StudioScene
from phone_app import Pilot,create_app


class Policy(TestCase):
    def setUp(self):
        folder=TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.marker=Path(folder.name)/'used'
        self.data=dict(AccountSid='AC'+'1'*32,From='+12025550121',To='+12025550122',
                       Direction='inbound',CallSid='CA'+'3'*32)
        self.policy=Pilot('https://studio.invalid',self.data['AccountSid'],
                          self.data['From'],self.data['To'],self.marker)

    def test_off_without_explicit_mode(self):
        with patch.dict(os.environ,{'FOLEY_PHONE_MODE':'true'}):
            self.assertEqual(create_app().routes,[])

    def test_race(self):
        with ThreadPoolExecutor(max_workers=8) as pool:
            self.assertEqual(sum(pool.map(self.policy.reserve,[self.data]*16)),1)
        self.assertEqual(self.marker.read_bytes(),b'')

    def test_fail_closed(self):
        self.marker.mkdir()
        self.assertFalse(self.policy.reserve(self.data))

    def test_no_identity_leak(self):
        for value in self.data.values():
            self.assertNotIn(value,repr(self.policy))

    def test_unexpected_fields(self):
        for name in self.data:
            self.assertFalse(self.policy.reserve({**self.data,name:'wrong'}))
        self.assertFalse(self.marker.exists())

    def test_misconfiguration(self):
        for origin in ['http://localhost','https://studio.invalid/','https://studio.invalid:443']:
            with self.assertRaises(ValueError):
                Pilot(origin,self.policy.account,self.policy.caller,self.policy.destination,self.marker)


class Editing(TestCase):
    def test_mismatched_cue(self):
        self.assertFalse(fits(('A penguin heard four beats.',),'a penguin','Three beats.'))
        self.assertFalse(fits(('A penguin saw the dark light.',),'a penguin'))
        self.assertFalse(fits(('A piano fell from a tree.',),'a penguin'))

    def test_authored_scenes(self):
        for genre in PLAYS:
            lines=studio_scene(genre,'Three beats. A secret.','make it about a confused penguin')
            self.assertIn('penguin',lines[0])
            self.assertIn('Three beats.',lines[1])
            self.assertEqual(len(lines),3)
            self.assertTrue(all(set(line.lower())<=set('abcdefghijklmnopqrstuvwxyz .,!?') for line in lines))

    def test_no_free_text_substitution(self):
        self.assertIsNone(studio_scene('space','One tap.','a penguin and my phone number'))

    def test_adaptation_label_and_undo(self):
        writer=Mock()
        writer.story.return_value=None
        c=Call(lambda _:bytes(320),writer=writer)
        start(c)
        digit(c,'2')
        initial=c.info['lines']
        c.improvise('a red umbrella',True)
        self.assertIsInstance(c.custom,StudioScene)
        self.assertTrue(c.snapshot()['adapted'])
        self.assertFalse(c.snapshot()['generated'])
        c.direct('replay')
        self.assertIn('umbrella',c.info['lines'][0])
        c.direct('undo')
        self.assertEqual(c.info['lines'],initial)
        self.assertFalse(c.snapshot()['adapted'])
