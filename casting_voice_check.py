"""Offline casting rehearsal with Vosk and FFmpeg's two Flite voices."""
import subprocess

from foley import decode, packets
from phone_voice import respond
from soundcast import ROLES, SCORE
from speech import Listener
from studio import Call
from test_studio import start, digit


def check():
    listener = Listener()
    for voice in ('slt', 'rms'):
        call = Call(lambda _: bytes(320))
        start(call)
        digit(call, '2')

        def say(words):
            call.state = 'ready'
            pcm = subprocess.check_output([
                'ffmpeg', '-v', 'error', '-f', 'lavfi', '-i',
                f'flite=text={words}:voice={voice}', '-ar', '8000', '-f', 's16le', '-'])
            respond(call, listener, decode(packets(pcm + bytes(12800))))

        say('cast my sound')
        assert 'Say cast' in call.info['lines'][0], voice
        for role in ('rain', 'wire', 'ticket', 'bell', 'steps', 'engine'):
            say('cast ' + role)
            assert call.custom[1].endswith(ROLES[role][2]), (voice, role, call.custom)
            if role == 'rain':
                say('go home')
                assert call.custom[-1] == SCORE['home'], voice
                say('stay on air')
                assert call.custom[-1] == SCORE['stay'], voice
        before = tuple(call.custom)
        for words in ('do not cast rain', 'do not go home', 'do not cast steps', 'cast cast'):
            say(words)
            assert call.custom == before, (voice, words, call.custom)
        print(voice, 'casting and endings passed', flush=True)


if __name__ == '__main__':
    check()
