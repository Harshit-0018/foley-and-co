import unittest
import binascii
import foley as f

class Probe(unittest.TestCase):
    def test_packet_count(self):
        self.assertEqual(len(list(f.packets(f.knocks()))),50)

    def test_roundtrip(self):
        self.assertEqual(f.bursts(f.decode(f.packets(f.knocks()))),[.1,.4,.7])

    def test_mix_timing(self):
        self.assertEqual(f.bursts(f.scene()),[.6,.9,1.2])

    def test_silence(self):
        self.assertEqual(f.bursts(f.decode(f.packets(bytes(16000)))),[])

    def test_bad_packet(self):
        with self.assertRaises(binascii.Error):
            f.decode(['??'])

    def test_overrun(self):
        with self.assertRaises(ValueError):
            f.mix(bytes(20),bytes(20),1)
