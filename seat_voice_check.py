"""Real Vosk through synthetic telephone audio, with no carrier or remote API."""
import audioop
import subprocess

from foley import decode, packets
from phone_voice import SpeechWindow
from seat_entry import SeatDecoder, SeatStream, seat_voice
from soundcast import SCORE
from speech import Listener
from studio import Call
from test_studio import start


def check():
    listener = Listener(seat=True)
    for voice in ('slt', 'rms'):
        call = Call(lambda _:bytes(320))
        SeatStream(call, listener)
        start(call)

        def say(words, *, streaming=False):
            pcm = subprocess.check_output([
                'ffmpeg', '-v', 'error', '-f', 'lavfi', '-i',
                f'flite=text={words}:voice={voice}', '-ar', '8000', '-f', 's16le', '-'])
            turns = [a for kind, a in SpeechWindow(phrase_grace=streaming).push(decode(packets(pcm+bytes(12800))))
                     if kind == 'utterance']
            assert len(turns) == 1
            if streaming:
                decoder = SeatDecoder(listener.model, listener.short_model)
                sample = audioop.ratecv(turns[0],2,1,8000,16000,None)[0]
                decoder.advance(sample[:8000],False)
                decoder.advance(sample,True)
                call.partial_transcript = decoder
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
        # Keep the full sentence, including the reason, through mu-law.
        # These positive fixtures use the voice with reliable open recognition.
        if voice == 'rms':
            for phrase, anchor in [('go home she saved you a plate', 'table'),
                                   ('go home because your sister needs you', 'family')]:
                turn = call.seat.turn
                say(phrase)
                assert call.seat.turn == turn+1 and call.seat.choice == 'home', call.seat
                assert anchor in call.seat.line and call.seat.source == 'fallback', call.seat
            print(voice, 'two spoken reasons retained through mu-law', flush=True)
        for refusal in ('do not go home','do not stay','home or stay'):
            previous = call.seat
            say(refusal, streaming=True)
            assert call.seat == previous, (voice,refusal,call.seat)
        print(voice, 'streaming refusals and ambiguous choice left the decision unchanged')
        call.close()
        print(voice, 'decline, borrow, endings and negation passed', flush=True)


if __name__ == '__main__':
    check()
