"""First attempts on two extra synthetic voices. No retry or audio fitting."""
import argparse
import audioop
from collections import Counter
from concurrent.futures import ThreadPoolExecutor

from seat_field_check import trial
from seat_fixtures import UNSEEN, HOLDOUT
from seat_speech_matrix import synthesize
from seat_stress_check import template
from speech import Listener

CASES = {
    'home': ('please go home', 'catch the last train', 'stay actually go home',
             'take the train home', 'well please head home', 'go home because family matters'),
    'stay': ('stay on air','keep broadcasting','go home actually stay','finish the show',
             'please stay here','stay on air because people are listening'),
    '': ('do not go home','maybe stay','take the train or stay','should you stay here',
         'go home wait','never keep broadcasting'),
}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--holdout',action='store_true',help='run the Phase 53 voice pair')
    args = parser.parse_args()
    listener = Listener(seat=True)
    template(0)
    total = Counter()
    with ThreadPoolExecutor(2) as pool:
        for voice in (HOLDOUT if args.holdout else UNSEEN):
            render = synthesize(voice)
            tasks = []
            for expected, phrases in CASES.items():
                for words in phrases:
                    raw = render(words)
                    clean = audioop.mul(raw,2,20000/audioop.max(raw,2))
                    tasks.append(pool.submit(trial,listener,voice,expected,words,'clean',clean))
            group = Counter()
            for task in tasks:
                row = task.result()
                print(*row, flush=True)
                group[row[-1]] += 1
            print(voice,dict(group))
            total.update(group)
    print('Unseen voices',dict(total))
    if total['held'] != 12 or total['wrong'] or sum(total.values()) != 36:
        raise SystemExit('Unexpected decision or missing control')


if __name__ == '__main__':
    main()
