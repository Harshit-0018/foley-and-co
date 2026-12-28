"""Real Vosk through synthetic telephone audio, with no carrier or remote API."""
import subprocess

from foley import decode, packets
from phone_voice import SpeechWindow
from seat_entry import SeatStream, seat_voice
from soundcast import SCORE
from speech import Listener
from studio import Call
from test_studio import start


def check():
    listener = Listener()
    for voice in ('slt', 'rms'):
        call = Call(lambda _:bytes(320))
        SeatStream(call, listener)
        start(call)

        def say(words):
            pcm = subprocess.check_output([
                'ffmpeg', '-v', 'error', '-f', 'lavfi', '-i',
                f'flite=text={words}:voice={voice}', '-ar', '8000', '-f', 's16le', '-'])
            turns = [a for kind, a in SpeechWindow().push(decode(packets(pcm+bytes(12800))))
                     if kind == 'utterance']
            assert len(turns) == 1
            seat_voice(call, listener, turns[0])
            assert call.state != 'recording'

        say('do not record me')
        assert not call.cue
        say('borrow')
        assert call.source == 'studio' and call.custom[0] == SCORE['opening'], (voice, call.info)
        for words, ending in [('go home','home'), ('do not stay','home'),
                              ('stay on air','stay'), ('do not go home','stay')]:
            say(words)
            assert call.custom[-1] == SCORE[ending], (voice, words, call.info)
        call.close()
        print(voice, 'decline, borrow, endings and negation passed', flush=True)


if __name__ == '__main__':
    check()
