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


def verify(path, digest):
    with path.open('rb') as src:
        if hashlib.file_digest(src,'sha256').hexdigest() != digest:
            raise ValueError('Fixture checksum mismatch for '+path.name)


def prepare(locale, *, install=False):
    repo,revision,stem,model,config = (VOICES | EXTRA)[locale]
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
    parser.add_argument('--extra', action='store_true', help='install the independent test pair only')
    for locale in (EXTRA if parser.parse_args().extra else VOICES):
        prepare(locale,install=True)
        print(locale,'verified')
