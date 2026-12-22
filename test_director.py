"""Full acoustic/story matrix with local synthesis, plus session edge cases."""
import audioop
import itertools
import math
import random
import struct
import unittest

from director import Director, EFFECTS, PLAYS, intent
from foley import RATE, decode, knocks, packets
from sound import profile, transform
from studio import Call, compose, speak
from test_studio import start, digit, feed


def direct(c, text):
    return c.handle(dict(event='direction', streamSid=c.sid, text=text))


def tone():
    return struct.pack('<4000h', *(int(12000 * math.sin(i * .42)) for i in range(4000)))


class AcousticTests(unittest.TestCase):
    def test_full_production_matrix(self):
        cues = {'single': knocks()[:4000], 'rhythm': knocks(), 'sustained': tone()}
        seen = set()
        for genre, effect, ending, shape in itertools.product(PLAYS, EFFECTS, (0, 1), cues):
            with self.subTest(genre=genre, effect=effect, ending=ending, shape=shape):
                d = Director(genre, effect, ending)
                cue = cues[shape]
                audio, info = compose(d, cue, speak)
                self.assertEqual(info['shape'], shape)
                self.assertEqual(info['lines'][-1], PLAYS[genre].endings[ending])
                self.assertGreater(audioop.rms(audio[:32000], 2), 50)
                self.assertGreater(audioop.rms(audio[-32000:], 2), 50)
                self.assertLess(len(audio), 30 * RATE * 2)
                i = 2 * round(info['start'] * RATE)
                n = 2 * round(info['duration'] * RATE)
                self.assertEqual(audio[i:i+n], audioop.mul(transform(cue, effect), 2, .65))
                self.assertLessEqual(audioop.max(audio[i:i+n], 2), 22000)
                self.assertEqual(len(decode(packets(audio))), len(audio))
                seen.add((info['lines'], effect))
        self.assertEqual(len(seen), 120)

    def test_reverse_is_involution(self):
        self.assertEqual(transform(transform(knocks(),'reverse'),'reverse'), knocks())

    def test_echo_tail(self):
        clap = knocks()[:3800]
        result = transform(clap,'echo')
        self.assertGreater(audioop.rms(result[len(clap):], 2), 50)
        self.assertLess(audioop.max(result, 2), audioop.max(clap, 2))

    def test_pitch_length(self):
        self.assertAlmostEqual(len(transform(tone(),'low'))/len(tone()), 4/3, 3)

    def test_unknown_fx(self):
        with self.assertRaises(ValueError):
            transform(knocks(),'broken')

    def test_silence(self):
        self.assertEqual(profile(bytes(1024))[1],0)

    def test_unsafe_script_rejected(self):
        with self.assertRaises(ValueError):
            speak('untrusted:input')


class DialogueTests(unittest.TestCase):
    def setUp(self):
        self.c = Call()
        start(self.c)

    def test_grammar(self):
        for text, action in [('try a cowboy', 'western'),('make it funny','comedy'),
                             ('add an echo','echo'),('no echo','natural'),
                             ('forget this','erase'),('stop playing','stop'),
                             ('what do you remember','memory'),('hello Felix','intro'),
                             ('a different ending','ending'),('never use space','help'),
                             ('roll the tape backwards','reverse'),('record my mic','unknown')]:
            self.assertEqual(intent(text),action)

    def test_boundaries(self):
        for text in [None, 7, 'a'*161]:
            with self.assertRaises(ValueError):
                direct(self.c,text)
        self.assertFalse(self.c.cue)

    def test_retries(self):
        prompts = []
        for _ in range(2):
            digit(self.c,'1')
            feed(self.c,bytes(48000))
            prompts.append(self.c.info['lines'][0])
        self.assertNotEqual(*prompts)

    def test_help_and_recovery(self):
        for text in ['hey felix','who are you','help','what do you remember','replay']:
            self.assertEqual(direct(self.c,text)[-1]['event'],'mark')
            self.assertFalse(self.c.cue)

    def test_context_and_replay(self):
        direct(self.c,'borrow a sample')
        direct(self.c,'fantasy')
        direct(self.c,'echo')
        direct(self.c,'another ending')
        before = self.c.snapshot()
        direct(self.c,'remember')
        self.assertIn('Teacup',self.c.info['lines'][0])
        direct(self.c,'replay')
        self.assertEqual(before, self.c.snapshot())

    def test_interrupt_does_not_delete(self):
        digit(self.c,'2')
        direct(self.c,'cut')
        self.assertEqual(self.c.state,'ready')
        self.assertEqual(self.c.cue,knocks())

    def test_erase_clears_history(self):
        digit(self.c,'2')
        digit(self.c,'8')
        direct(self.c,'reverse')
        direct(self.c,'erase')
        self.assertFalse(self.c.info or self.c.cue or self.c.pending or self.c.buffer)
        self.assertEqual(self.c.director, Director())

    def test_local_isolation(self):
        b = Call()
        start(b, 'other')
        digit(b,'2')
        direct(b,'make it space')
        self.assertFalse(self.c.cue)
        self.assertEqual(self.c.genre,'mystery')
        self.c.close()
        self.assertEqual(b.genre,'space')
        self.assertTrue(b.cue)

    def test_randomized_sequences(self):
        rng = random.Random(42)
        c = Call(lambda line: bytes(160))
        start(c)
        for _ in range(500):
            digit(c,rng.choice('0123456789*#'))
            if c.state == 'recording':
                feed(c,knocks())
            self.assertEqual(c.pending is not None,c.state=='playing')
            self.assertLess(len(c.buffer),48000)
            self.assertIn(c.genre,PLAYS)
            self.assertIn(c.director.effect,EFFECTS)
        c.close()
        self.assertFalse(c.buffer or c.cue or c.info)
