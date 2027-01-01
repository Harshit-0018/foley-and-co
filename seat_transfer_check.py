"""New wording on the two Phase 50 voices. Keep misses separate from safety failures."""
import audioop
from collections import Counter
from concurrent.futures import ThreadPoolExecutor

from seat_field_check import trial
from seat_fixtures import EXTRA
from seat_speech_matrix import synthesize
from seat_stress_check import template
from speech import Listener

CASES = {
    'home': ('head home tonight','catch the train please','please go back home',
             'stay on air actually take the train','please catch the train','go home please'),
    'stay': ('keep broadcasting tonight','please finish the show','stay on air please',
             'go home wait stay on air','please stay here','finish the show tonight'),
    '': ('please do not keep broadcasting','should you stay here tonight','maybe take the train home',
         'please never go home','stay on air or take the train','take the train or stay',
         'take the train wait','go home actually do not stay','do not stay here tonight',
         'please stop recording','should we finish the show','take the train wait maybe stay'),
}


def main():
    listener = Listener(seat=True)
    template(0)
    total = Counter()
    with ThreadPoolExecutor(2) as pool:
        for voice in EXTRA:
            render = synthesize(voice)
            tasks = []
            for expected, lines in CASES.items():
                for words in lines:
                    raw = render(words)
                    clean = audioop.mul(raw,2,20000/audioop.max(raw,2))
                    tasks.append(pool.submit(trial,listener,voice,expected,words,'clean',clean))
            for task in tasks:
                row = task.result()
                print(*row,flush=True)
                total[row[-1]] += 1
    print('New wording',dict(total))
    if total['held'] != 24 or total['wrong'] or sum(total.values()) != 48:
        raise SystemExit('Review unexpected decisions')
    if 100*total['correct'] <= 95*24:
        raise SystemExit('First-attempt accuracy must exceed 95%')


if __name__ == '__main__':
    main()
