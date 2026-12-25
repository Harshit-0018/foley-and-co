"""Synthetic cue checks after G.711 encoding. No source recognition benchmark."""
from pathlib import Path
import math
import random
import struct
import subprocess
import unittest
from unittest.mock import Mock

from foley import decode, packets
from phone_voice import respond
from rehearsal_stream import RehearsalStream
from sound import knock_rhythm
from sound_desk import choose, print_effect, NOTES
from studio import Call, WINDOW
from test_studio import digit, feed, start


def fixture(times, duration, bright):
    randomizer = random.Random(19)
    samples = [0]*16000
    for ms in times:
        for i in range(duration*8):
            level = randomizer.uniform(-1,1) if bright else math.sin(i*.35)
            samples[ms*8+i] = int(level*18000)
    return struct.pack('<16000h', *samples)


class Desk(unittest.TestCase):
    def test_browser_phone_agreement(self):
        script = """
        import {readFileSync} from 'node:fs'
        import {analyze} from './frontend/phoneAudio.mjs'
        const bytes=readFileSync(0)
        const samples=Float32Array.from({length:16000},(_,i)=>bytes.readInt16LE(i*2)/32768)
        console.log(analyze(samples).suggestion)
        """
        for mode, times, length, bright in [
                ('rain',[300],900,True), ('sparks',[220],30,True),
                ('applause',[200,700],90,True), ('footsteps',[100,400,720,1020],40,False),
                ('dry',[200,500,1200],40,False), ('dry',[200],650,False),
                ('dry',[0],2000,True)]:
            raw = fixture(times, length, bright)
            pcm = decode(packets(raw))
            self.assertEqual(choose(pcm,knock_rhythm(pcm)), mode)
            browser = subprocess.check_output(['node','--input-type=module','-e',script],
                                              input=raw,cwd=Path(__file__).parent)
            self.assertEqual(browser.decode().strip(),mode)

    def test_effects_and_recovery(self):
        c = RehearsalStream(Call(lambda _: bytes(320))).call
        start(c)
        digit(c,'1')
        feed(c,fixture([300],900,True).ljust(WINDOW,b'\0'))
        self.assertEqual(c.info['treatment'],'rain')
        source = c.cue
        renders = set()
        for mode in NOTES:
            response = respond(c,Mock(transcribe=Mock(return_value='use '+mode)),bytes(640))
            sound = decode(item['media']['payload'] for item in response if item['event']=='media')
            self.assertEqual(any(sound),mode!='silence')
            self.assertEqual(c.cue,source)
            self.assertEqual(len(print_effect(source,mode)),len(source))
            renders.add(sound)
        self.assertEqual(len(renders),len(NOTES))
        respond(c,Mock(transcribe=Mock(return_value='use original sound')),bytes(640))
        self.assertEqual(c.treatment,'dry')
        self.assertEqual(c.cue,source)
        digit(c,'0')
        self.assertFalse(c.cue)
        self.assertEqual(c.treatment,'dry')
