"""Offline English transcription. Install the model explicitly with python speech.py."""
import base64
import hashlib
import json
import os
from pathlib import Path
import shutil
import tempfile
import urllib.request
import zipfile

NAME = 'vosk-model-small-en-us-0.15'
MODEL = Path(os.getenv('FOLEY_SPEECH_MODEL', Path.home()/'.cache'/'foley'/NAME))
DIGEST = '30f26242c4eb449f948e42cb302dd7a686cb29a3423a8367f99ff41780942498'


def install():
    if MODEL.is_dir():
        return
    MODEL.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=MODEL.parent) as tmp:
        url = 'https://alphacephei.com/vosk/models/'+NAME+'.zip'
        archive = Path(tmp)/'model.zip'
        with urllib.request.urlopen(url,timeout=120) as src, archive.open('wb') as out:
            while chunk := src.read(1024*1024):
                out.write(chunk)
                if out.tell() > 45000000:
                    raise ValueError('Unexpected model size')
        with archive.open('rb') as src:
            if hashlib.file_digest(src,'sha256').hexdigest() != DIGEST:
                raise ValueError('Speech model checksum mismatch')
        with zipfile.ZipFile(archive) as z:
            z.extractall(tmp)
        (Path(tmp)/NAME).rename(MODEL)


def seat_model(vosk, *, short=False):
    """Limit decoder search on the bundled English model without editing the cache."""
    if MODEL.name != NAME:
        return None
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        try:
            shutil.copytree(MODEL/'conf', root/'conf')
            config = root/'conf'/'model.conf'
            text = config.read_text()
            minimum, maximum, beam = (10,65,6.0) if short else (60,800,8.0)
            for old,new in (('min-active=200',f'min-active={minimum}'),
                            ('max-active=3000',f'max-active={maximum}'), ('beam=10.0',f'beam={beam}')):
                if '--'+old not in text.splitlines():
                    return None
                text = text.replace('--'+old, '--'+new)
            config.write_text(text)
            for name in ('am','graph','ivector'):
                (root/name).symlink_to((MODEL/name).resolve(), target_is_directory=True)
        except OSError:
            return None
        return vosk.Model(tmp)


class Listener:
    def __init__(self, *, seat=False):
        import vosk
        vosk.SetLogLevel(-1)
        self.model = (seat_model(vosk) if seat else None) or vosk.Model(str(MODEL))

        # Both use the full vocabulary. Keep the wider search for sentences
        # and for the independent constrained choice and refusal pass.
        self.short_model = (seat_model(vosk, short=True) if seat else None) or self.model

    def transcribe(self, payload):
        if not isinstance(payload,str) or len(payload)>512000:
            raise ValueError('Speech must be at most twelve seconds')
        pcm = base64.b64decode(payload,validate=True)
        if len(pcm)%2:
            raise ValueError('Invalid PCM')
        return PartialTranscript(self.model).feed(pcm, final=True)


def recognize_choice(model, pcm, choices, *, threshold=.72, inspect_words=None):
    """Second pass limited to reversible story directions, with an unknown-word path."""
    from vosk import KaldiRecognizer
    if not pcm or len(pcm) > 4*32000:
        return ''
    decoder = KaldiRecognizer(model,16000,json.dumps([*choices,'[unk]']))
    decoder.SetWords(True)
    decoder.AcceptWaveform(pcm)
    return choice_result(decoder, choices, threshold, inspect_words=inspect_words)


def choice_result(decoder, choices, threshold=.72, *, inspect_words=None):
    """Apply the same full-phrase confidence rule to streamed and batch audio."""
    result=json.loads(decoder.FinalResult())
    text=result.get('text','')
    words=result.get('result',[])
    if text in choices and words and min(w['conf'] for w in words)>=threshold:
        if inspect_words and 'end' in words[-1]:
            inspect_words(words)
        return text
    return ''


class PartialTranscript:
    """One utterance, one native decoder. Only feed complete 125 ms chunks early."""
    def __init__(self, model):
        self.model = model
        self.decoder = None
        self.offset = 0
        self.words = []

    def feed(self, pcm, final=False):
        if self.decoder is None:
            from vosk import KaldiRecognizer
            self.decoder = KaldiRecognizer(self.model,16000)
        limit = len(pcm) if final else len(pcm)//4000*4000
        while self.offset < limit:
            end = min(self.offset+4000,limit)
            if self.decoder.AcceptWaveform(pcm[self.offset:end]):
                self.words.append(json.loads(self.decoder.Result())['text'])
            self.offset = end
        if final:
            self.words.append(json.loads(self.decoder.FinalResult())['text'])
            return ' '.join(self.words).strip()[:240]


if __name__ == '__main__':
    install()
    print('Speech model ready at', MODEL)
