"""Optional, local-only Piper voice. Download only via python neural_voice.py."""
import audioop
import hashlib
import json
import os
from pathlib import Path
import threading
import urllib.request

NAME = 'en_US-ljspeech-medium.onnx'
URL = 'https://huggingface.co/rhasspy/piper-voices/resolve/main/en/en_US/ljspeech/medium/'
PATH = Path(os.getenv('FOLEY_VOICE', Path.home()/'.cache'/'foley'/NAME))
FILES = {PATH:'6f52a751e2349abe7a76735eb09dc1875298c77ea2342ffd2fef79ff81b87f22',
         Path(str(PATH)+'.json'):'141d612cc0a95ed7efc1ca936b845c2364967f2e9217c5dbfcf69fc4d6c65860'}


def check(path):
    with path.open('rb') as src:
        if hashlib.file_digest(src,'sha256').hexdigest() != FILES[path]:
            raise ValueError('Unexpected voice checksum')


def install():
    PATH.parent.mkdir(exist_ok=True,parents=True)
    for path in FILES:
        if not path.is_file():
            name = NAME + ('.json' if path.suffix=='.json' else '')
            with urllib.request.urlopen(URL+name, timeout=150) as src:
                data = src.read(70000000)
            if hashlib.sha256(data).hexdigest() != FILES[path]:
                raise ValueError('Bad voice download')
            path.write_bytes(data)
        check(path)


class Narrator:
    def __init__(self):
        from piper import PiperVoice, PiperConfig
        import onnxruntime as ort
        ort.disable_telemetry_events()
        for path in FILES:
            check(path)
        config = PiperConfig.from_dict(json.loads(Path(str(PATH)+'.json').read_text()))
        options = ort.SessionOptions()
        options.intra_op_num_threads = 2
        options.inter_op_num_threads = 1
        self.lock = threading.Lock()
        self.model = PiperVoice(ort.InferenceSession(str(PATH),options,
                                providers=['CPUExecutionProvider']),config)

    def __call__(self,line):
        from piper import SynthesisConfig
        pace = .88 if '!' in line else .97
        cfg = SynthesisConfig(length_scale=pace, noise_scale=.42,noise_w_scale=.35)
        with self.lock:
            chunks = list(self.model.synthesize(line, syn_config=cfg))
        if not chunks:
            raise ValueError('Empty voice output')
        raw = bytes(1600).join(c.audio_int16_bytes for c in chunks)
        pcm = audioop.ratecv(raw,2,1,chunks[0].sample_rate,8000,None)[0]
        return audioop.mul(pcm,2,.85)


if __name__=='__main__':
    install()
    print('Voice model verified')
