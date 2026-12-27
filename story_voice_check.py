"""Exercise irreversible-control boundaries and real 8 kHz speech, entirely on loopback."""
import subprocess

from foley import decode, packets
from phone_voice import respond
from speech import Listener
from studio import Call, FORMAT


def check():
    listener = Listener()
    for voice in ('slt','rms'):
        call = Call(lambda _: bytes(320))
        call.handle(dict(event='start',start=dict(streamSid='local',mediaFormat=FORMAT)))
        steps = [
            ('play the last broadcast', 'start'), ('light the lamp', 'lamp'),
            ('stay ashore', 'shore'), ('rewind', 'lamp'), ('board the boat', 'sail'),
            ('resume bell', 'bell'), ('listen quietly', 'listen'),
            ('what happens next', 'listen'), ('story so far', 'listen'),
            ('can you hear me', 'listen'), ('why do birds sing', 'listen')
        ]
        for words, expected in steps:
            audio = subprocess.check_output(['ffmpeg','-v','error','-f','lavfi','-i',
                'flite=text='+words+':voice='+voice,'-ar','8000','-f','s16le','-'])
            respond(call, listener, decode(packets(audio+bytes(12800))))
            assert getattr(call.custom,'path',('',))[-1] == expected, (voice, words, call.info)
            assert call.source=='studio' and call.state!='recording'
            if words=='what happens next':
                assert 'microphone' in call.info['lines'][0]
            if words=='story so far':
                assert 'ring the bell' in call.info['lines'][0]
        call.close()
        assert not call.cue and not call.custom
        print(voice, 'passed', len(steps), 'spoken directions and controls')


if __name__=='__main__':
    check()
