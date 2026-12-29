"""Speculative recognition must never decide a turn early or reuse changed audio."""
import asyncio
import unittest
from unittest.mock import patch, Mock
from phone_voice import SpeechWindow
from seat_entry import SeatDecoder
from seat_stress_check import line
from speech import Listener
from foley import FRAME


class Prediction(unittest.TestCase):
    def setUp(self):
        self.factory = patch('seat_entry.PartialTranscript').start()
        self.narrow = patch('seat_entry.recognize_choice',return_value='go home').start()
        self.addCleanup(patch.stopall)
        self.decoder = SeatDecoder(object())
        self.decoder.open.feed.return_value = 'go home'
        self.pcm = bytes(4000)+bytes(6400)

    def test_exact_match_finalizes_only_once(self):
        self.decoder.advance(self.pcm,True)
        self.decoder.advance(self.pcm[:-80],False)
        self.assertEqual(self.decoder.finish(self.pcm),('go home','go home'))
        self.decoder.open.feed.assert_called_once_with(self.pcm,final=True)
        self.narrow.assert_called_once()

    def test_single_changed_sample_requires_fresh_transcript(self):
        self.decoder.advance(self.pcm,True)
        fresh = self.factory.return_value = Mock()
        fresh.feed.return_value = 'do not go home'
        changed = self.pcm[:-2]+b'\1\0'
        self.assertEqual(self.decoder.finish(changed),('do not go home',None))
        fresh.feed.assert_called_once_with(changed,final=True)

    def test_correction_during_pause_invalidates_prediction(self):
        self.decoder.advance(self.pcm,True)
        fresh = self.factory.return_value = Mock()
        fresh.feed.return_value = 'home or stay'
        resumed = self.pcm[:-3200]+bytes([1])*6400
        self.decoder.advance(resumed,False)
        self.decoder.advance(resumed+bytes(4000),True)
        self.assertIsNone(self.decoder.result)
        self.assertEqual(self.decoder.finish(resumed+bytes(4000)),('home or stay',None))
        self.narrow.assert_called_once()

    def test_long_utterance_restarts_wider_search_from_the_beginning(self):
        regular, quick = object(), object()
        short, wide = Mock(), Mock()
        short.model, wide.model = quick, regular
        self.factory.side_effect = [short,wide]
        decoder = SeatDecoder(regular,quick)
        pcm = bytes(decoder.SHORT_LIMIT+640)
        decoder.advance(pcm[:4000],False)
        decoder.advance(pcm,False)
        short.feed.assert_called_once_with(pcm[:4000])
        wide.feed.assert_called_once_with(pcm)
        self.assertEqual(self.factory.call_args.args,(regular,))

    def test_no_shorter_pause_or_early_commit(self):
        for n,quiet in [(32,21),(55,29)]:
            window = SpeechWindow(phrase_grace=True)
            window.on_progress = Mock()
            loud = b'\x00\x20'*FRAME
            silent = bytes(2*FRAME)
            self.assertEqual(list(window.push(loud*n+silent*(quiet-1))),[('interrupt',None)])
            self.assertTrue(any(c.args[1]>0 for c in window.on_progress.call_args_list))
            self.assertEqual(list(window.push(silent)),[('utterance',loud*n+silent*quiet)])


class Privacy(unittest.IsolatedAsyncioTestCase):
    async def test_busy_decoder_only_catches_up_to_latest_snapshot(self):
        link = line(2)
        link.listener = Listener.__new__(Listener)
        link.listener.model = object()
        calls = []
        started, release = asyncio.Event(), asyncio.Event()

        async def delayed(action,pcm,predict):
            calls.append((len(pcm),predict))
            started.set()
            await release.wait()

        link.run_native = delayed
        frame = bytes(2*FRAME)
        link.progress([frame]*8)
        await started.wait()
        for length in (12,16,20,24):
            link.progress([frame]*length)
        release.set()
        await link.feeding
        self.assertEqual(calls,[(8*640-2,False),(24*640-2,False)])
        self.assertIsNone(link.partial.latest)

    async def test_no_prediction_for_background_audio_or_missing_take(self):
        link = line(1)
        link.listener = Listener.__new__(Listener)
        link.listener.model = object()
        async def record(action,pcm,predict):
            self.assertFalse(predict)
        link.run_native = record
        link.progress([b'\1\0'*FRAME]*12,16)
        await link.feeding
        link.call.erase()
        link.progress([bytes(2*FRAME)]*12,16)
        await link.feeding
