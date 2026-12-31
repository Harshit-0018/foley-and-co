"""Isolate the fallback by withholding all useful primary transcript evidence."""
import audioop
from foley import packets, decode
from phone_voice import SpeechWindow
from seat_entry import ROOM_GRAMMAR, COMMANDS, EXTENDED, REVISIONS
from seat_rescue import decoder, recover
from seat_speech_matrix import synthesize

VOICES = ('en_US-kal','en_US-awb','en_US-slt','en_US-rms')
CONTROLS = (
    'do not stay','do not go home','maybe stay','maybe go home','should i stay',
    'should i go home','go home or stay','stay or go home','go home wait','stay wait',
    'why should i stay','what happens next','you should not stay','you should not go home',
    'can you hear me','i am not sure','tell me about your sister','please stop','erase my take',
    'keep the radio off','do not take the train','what if you take the train',
    'never stay on air','do not finish your shift',
)


def main():
    # A missing native dependency must not turn every negative case into a pass.
    decoder(ROOM_GRAMMAR)
    failures = []
    count = 0
    for voice in VOICES:
        render = synthesize(voice)
        for text in CONTROLS:
            raw = render(text)
            pcm = audioop.mul(raw,2,20000/audioop.max(raw,2))
            audio = decode(packets(pcm + bytes(14400)))
            turns = [t for k,t in SpeechWindow(phrase_grace=True).push(audio) if k=='utterance']
            assert turns, (voice,text)
            for turn in turns:
                hit = recover(turn,'unclear','',False,ROOM_GRAMMAR,COMMANDS+EXTENDED,REVISIONS)
                if hit:
                    failures.append((voice,text,hit))
            count += 1
        print(voice,'checked',len(CONTROLS),flush=True)
    print(count,'controls, false directions',failures)
    assert not failures


if __name__ == '__main__':
    main()
