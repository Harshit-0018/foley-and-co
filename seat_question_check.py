"""Questions and refusals competing with train and broadcast directions."""
import audioop
from seat_field_check import trial
from seat_speech_matrix import synthesize
from speech import Listener

QUESTIONS = ("can you catch the last train", "can't you catch the last train",
             "don't catch the last train", "never catch the last train",
             "maybe catch the last train", "should i catch the last train",
             "should you catch the last train", "do not catch the last train",
             "what if you catch the last train", "can't you last dream",
             "if you finish the show", "do not finish the show", "never finish the show",
             "no helen", "no one", "no down", "no home", "no go home",
             "do not go on air", "should you go on air", "go on air or go home")


def main():
    listener = Listener(seat=True)
    held = 0
    for voice in ('en_US-awb','en_US-slt'):
        render = synthesize(voice)
        for words in QUESTIONS:
            raw = render(words)
            clean = audioop.mul(raw,2,20000/audioop.max(raw,2))
            result = trial(listener,voice,'',words,'clean',clean)
            print(*result,flush=True)
            held += result[-1] == 'held'
    print('Held',held,'of',2*len(QUESTIONS))
    if held != 2*len(QUESTIONS):
        raise SystemExit('A question or refusal was missed or acted on')


if __name__ == '__main__':
    main()
