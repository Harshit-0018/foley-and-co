"""Offline regression tests. Run python -m unittest test_rhythm_parity with Node on PATH."""
import math
from pathlib import Path
import struct
import subprocess
import unittest

from sound import knock_rhythm
from foley import FRAME, RATE, decode, packets


def take(times_ms, amplitude=16000):
    """Two seconds of signed 16-bit PCM with short, decaying desk taps."""
    samples = [0] * (2 * RATE)
    for ms in times_ms:
        start = ms * RATE // 1000
        for i in range(RATE // 20):
            value = int(amplitude * math.exp(-i / 105) * math.sin(i * .44))
            samples[start + i] = max(-32768, min(32767, value))
    return struct.pack(f"<{len(samples)}h", *samples)


def classify(pcm):
    # Use the actual player classifier so the test cannot drift from its thresholds.
    script = """
        import {readFileSync} from 'node:fs';
        import {timing} from './frontend/rhythm.mjs';
        const pcm = readFileSync(0);
        const samples = new Float32Array(pcm.length / 2);
        for (let i = 0; i < samples.length; i++)
            samples[i] = pcm.readInt16LE(2 * i) / 32768;
        console.log(timing(samples, Number(process.argv[1])));
    """
    return subprocess.check_output(
        ["node", "--input-type=module", "-e", script, str(RATE)],
        input=pcm, cwd=Path(__file__).resolve().parent,
    ).decode().strip()


class RhythmParity(unittest.TestCase):
    def check_take(self, expected, times, amplitude=16000):
        original = take(times, amplitude)
        frames = list(packets(original))
        self.assertEqual(len(frames), 2 * RATE // FRAME)
        restored = decode(frames)
        self.assertEqual(len(restored), len(original))
        before, after = classify(original), classify(restored)
        self.assertEqual((knock_rhythm(original), knock_rhythm(restored)), (before, after))
        self.assertEqual((before, after), (expected, expected), "raw, phone")

    def test_original_ending(self):
        self.check_take("regular", [157, 457, 757])

    def test_after_dark(self):
        self.check_take("held", [200, 430, 1140])

    def test_missing(self):
        self.check_take("unclear", [200, 430])

    def test_extra(self):
        self.check_take("unclear", [150, 410, 700, 1100])

    def test_silence(self):
        self.check_take("unclear", [])

    def test_clipped_after_dark(self):
        self.check_take("held", [200, 430, 1140], amplitude=90000)

    def test_minimum_pause(self):
        self.check_take("regular", [200, 400, 740])
        self.check_take("held", [200, 400, 750])

    def test_relative_pause(self):
        self.check_take("regular", [200, 600, 1210])
        self.check_take("held", [200, 600, 1220])
