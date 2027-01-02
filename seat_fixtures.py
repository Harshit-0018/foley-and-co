"""Explicitly install optional, test-only Piper voices. Never run by the server."""
import argparse
import hashlib
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.request import urlopen
from urllib.error import HTTPError

ROOT = Path.home()/'.cache/foley/fixtures'
VOICES = {
    'en_GB': (
        'rhasspy/piper-voices', 'b35e8d70c72a6e090b48d2886a80bce91d8a9593',
        'en/en_GB/alba/medium/en_GB-alba-medium',
        '1f9da809b6da1ef4190bb5dd6cce4f4af803274539e9cf9e0693085150bac3d7',
        'ed4b1f015a8aae5eb26d4bdeed7b712c660f5698a0dd954aa6df9c8be60b900b'),
    'en_IN': (
        'navgurukul-ai-labs/text-to-speech-en-IN-piper', 'a4ff93ef95684b5dafc3800b99fb78a6b4c30235',
        'en_IN-dataset=spicor-english-base=ljspeech-epochs=1089',
        'e19debae94b70ecc9d22603820373c4dc9bfceb4de8675e1138d2072fca11494',
        '108c16883ad72e74f8c1894dd75b045fc955d4c3b338e4a501737cf6c85ce99e'),
}


EXTRA = {
    'ryan': (
        'rhasspy/piper-voices', 'b35e8d70c72a6e090b48d2886a80bce91d8a9593',
        'en/en_US/ryan/medium/en_US-ryan-medium',
        '33b53106e049f68a51f014e4fa10bf5a04e0f7d6668692dc05228cc4554c1d71',
        'd29061675e660113d51f81650e922134d94cab750271f9ce2bcb05121f925a60'),
    'southern': (
        'rhasspy/piper-voices', 'b35e8d70c72a6e090b48d2886a80bce91d8a9593',
        'en/en_GB/southern_english_female/low/en_GB-southern_english_female-low',
        'f2f37aed1b3a093476f719d1379ba0c0b1b1cf6f1ef99288e2ebf502971a07c3',
        'a1af43310f8756161506e849a2863d342a98b0853af9e2437581d39e9922d0e5'),
}


UNSEEN = {
    'lessac': (
        'rhasspy/piper-voices', 'b35e8d70c72a6e090b48d2886a80bce91d8a9593',
        'en/en_US/lessac/medium/en_US-lessac-medium',
        '5efe09e69902187827af646e1a6e9d269dee769f9877d17b16b1b46eeaaf019f',
        'efe19c417bed055f2d69908248c6ba650fa135bc868b0e6abb3da181dab690a0'),
    'cori': (
        'rhasspy/piper-voices', 'b35e8d70c72a6e090b48d2886a80bce91d8a9593',
        'en/en_GB/cori/medium/en_GB-cori-medium',
        '2e0a55e140de672aa19b182602b407607bd2e6c35fc6020c0b1516053c02e995',
        '7204f5ead17759278419129290e51ebb414f09f7ac6cd0e567532592956bbbac'),
}


HOLDOUT = {
    'northern': (
        'rhasspy/piper-voices', 'b35e8d70c72a6e090b48d2886a80bce91d8a9593',
        'en/en_GB/northern_english_male/medium/en_GB-northern_english_male-medium',
        '41199d55776c142c151e018cf77bea80ca5f01b7b834f81cd781df5b751bf2fb',
        '0159d481609238e47e31114496d004b86d7b49d1f95a81adfb6e5ff758d99013'),
    'amy': (
        'rhasspy/piper-voices', 'b35e8d70c72a6e090b48d2886a80bce91d8a9593',
        'en/en_US/amy/medium/en_US-amy-medium',
        'cf9ccdec59f05adee47173f6fb4d89e8b0c5f30c178748d2572fe4efd1d2724c',
        '27490c2197e3e7b566b051fc0b1dae21200e72b44c209731419effdbbe0789e5'),
}


def verify(path, digest):
    with path.open('rb') as src:
        if hashlib.file_digest(src,'sha256').hexdigest() != digest:
            raise ValueError('Fixture checksum mismatch for '+path.name)


def prepare(locale, *, install=False):
    repo,revision,stem,model,config = (VOICES | EXTRA | UNSEEN | HOLDOUT)[locale]
    for ext,digest in (('.onnx',model),('.onnx.json',config)):
        destination = ROOT/(locale+ext)
        if not destination.exists() and install:
            ROOT.mkdir(parents=True,exist_ok=True)
            with TemporaryDirectory(dir=ROOT) as tmp:
                part = Path(tmp)/destination.name
                url = f'https://huggingface.co/{repo}/resolve/{revision}/{stem}{ext}'
                try:
                    source = urlopen(url,timeout=120)
                except HTTPError as error:
                    if error.code != 404:
                        raise
                    source = urlopen(url.replace(revision,'main'),timeout=120)
                with source,part.open('wb') as handle:
                    while chunk := source.read(1024*1024):
                        handle.write(chunk)
                        if handle.tell()>90000000:
                            raise ValueError('Unexpected fixture size')
                verify(part,digest)
                part.replace(destination)
        verify(destination,digest)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group()
    group.add_argument('--extra', action='store_true', help='install Ryan and Southern English Female')
    group.add_argument('--unseen', action='store_true', help='install Lessac and Cori')
    group.add_argument('--holdout', action='store_true', help='install Northern English Male and Amy')
    args = parser.parse_args()
    fixtures = HOLDOUT if args.holdout else UNSEEN if args.unseen else EXTRA if args.extra else VOICES
    for locale in fixtures:
        prepare(locale,install=True)
        print(locale,'verified')
