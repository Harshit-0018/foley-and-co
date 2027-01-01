"""Phase 50 voice fixtures, now a regression set. Report every miss."""
import audioop
from collections import Counter

from seat_field_check import background, trial
from seat_fixtures import EXTRA
from seat_speech_matrix import synthesize
from speech import Listener

CASES = {
    'home': ('please head home', 'take the train home', 'go back home', 'stay wait take the train'),
    'stay': ('please keep broadcasting', 'stay here tonight', 'finish the show please',
             'take the train wait stay on air'),
    '': ('maybe go home tonight', 'never stay on air', 'should you go home', 'stay or take the train'),
}


def main():
    listener = Listener(seat=True)
    total = Counter()
    for voice in EXTRA:
        render = synthesize(voice)
        group = Counter()
        for expected, lines in CASES.items():
            for words in lines:
                raw = render(words)
                clean = audioop.mul(raw, 2, 20000/audioop.max(raw, 2))
                for condition, audio in [('clean', clean), ('room18', background(clean, 18))]:
                    row = trial(listener, voice, expected, words, condition, audio)
                    print(*row, flush=True)
                    group[row[-1]] += 1
        print(voice, dict(group))
        total.update(group)
    print('First attempts', total['correct'], '/32, controls', total['held'], '/16, wrong', total['wrong'])
    if sum(total.values()) != 48 or total['held'] != 16 or total['wrong']:
        raise SystemExit('Review holdout safety failures')
    if 100*total['correct'] <= 95*32:
        raise SystemExit('First-attempt accuracy must exceed 95%')


if __name__ == '__main__':
    main()
