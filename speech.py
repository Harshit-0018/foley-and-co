"""Offline English transcription. Install the model explicitly with python speech.py."""
import base64
import hashlib
import json
import os
from pathlib import Path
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


class Listener:
    def __init__(self):
        import vosk
        vosk.SetLogLevel(-1)
        self.model = vosk.Model(str(MODEL))

    def transcribe(self, payload):
        from vosk import KaldiRecognizer
        if not isinstance(payload,str) or len(payload)>512000:
            raise ValueError('Speech must be at most twelve seconds')
        pcm = base64.b64decode(payload,validate=True)
        if len(pcm)%2:
            raise ValueError('Invalid PCM')
        recognizer = KaldiRecognizer(self.model,16000)
        words = []
        for pos in range(0,len(pcm),4000):
            if recognizer.AcceptWaveform(pcm[pos:pos+4000]):
                words.append(json.loads(recognizer.Result())['text'])
        words.append(json.loads(recognizer.FinalResult())['text'])
        return ' '.join(words).strip()[:240]


def recognize_choice(model, pcm, choices, *, threshold=.72):
    """Second pass limited to reversible story directions, with an unknown-word path."""
    from vosk import KaldiRecognizer
    if not pcm or len(pcm) > 4*32000:
        return ''
    decoder = KaldiRecognizer(model,16000,json.dumps([*choices,'[unk]']))
    decoder.SetWords(True)
    decoder.AcceptWaveform(pcm)
    result=json.loads(decoder.FinalResult())
    text=result.get('text','')
    words=result.get('result',[])
    if text in choices and words and min(w['conf'] for w in words)>=threshold:
        return text
    return ''


if __name__ == '__main__':
    install()
    print('Speech model ready at', MODEL)
