"""Additional synthetic voice and room checks, independent of the Phase 46 cases."""
import audioop
import math
import random
from array import array
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy

from seat_speech_matrix import deliver, synthesize
from seat_stress_check import template
from speech import Listener

VOICES = ('en_US-awb','en_US-kal')
PHRASES = {
    'home': ('go home', 'please take the train', 'head back home', 'stay wait go home',
             'catch the last train', 'you should go home'),
    'stay': ('stay on air', 'please stay on air', 'finish your shift', 'go home wait stay',
             'keep the radio on', 'you should stay'),
    '': ('do not go home', 'do not stay', 'stay or go home', 'maybe stay'),
}


def background(pcm, snr):
    """Mix continuous low rumble and filtered room noise at a measured RMS ratio."""
    rng = random.Random(48)
    noise = array('h')
    low = 0
    for i in range(len(pcm)//2):
        low = .84*low + rng.uniform(-700,700)
        noise.append(round(low+650*math.sin(2*math.pi*120*i/8000)))
    scale = audioop.rms(pcm,2)/(audioop.rms(noise,2)*10**(snr/20))
    return audioop.add(pcm,audioop.mul(noise,2,scale),2)


def trial(listener, voice, expected, words, condition, pcm):
    call = deepcopy(template(0))
    try:
        turns, choices = deliver(listener,call,pcm)
        if any(choice != expected for choice in choices):
            result = 'wrong'
        elif expected:
            result = 'correct' if turns == 1 and choices == [expected] else 'miss'
        else:
            result = 'held' if turns and not choices else 'miss'
        return voice, words, condition, result
    finally:
        call.close()


def main():
    listener = Listener(seat=True)
    template(0)
    total = Counter()
    by_condition = {name: Counter() for name in ('clean','room18','room12')}
    revisions = Counter()
    with ThreadPoolExecutor(2) as pool:
        for voice in VOICES:
            render = synthesize(voice)
            cases = []
            for expected, phrases in PHRASES.items():
                for words in phrases:
                    raw = render(words)
                    clean = audioop.mul(raw,2,20000/audioop.max(raw,2))
                    for label, audio in [('clean',clean),('room18',background(clean,18)),('room12',background(clean,12))]:
                        cases.append((listener,voice,expected,words,label,audio))
            group = Counter()
            for result in pool.map(lambda args:trial(*args),cases):
                print(*result,flush=True)
                _, words, condition, outcome = result
                group[outcome] += 1
                by_condition[condition][outcome] += 1
                if ' wait ' in words:
                    revisions[outcome] += 1
            print(voice,dict(group),flush=True)
            total.update(group)
    for name, counts in by_condition.items():
        print(name,dict(counts))
    print('Mid-sentence revisions',dict(revisions))
    print('Additional cases',dict(total),flush=True)
    assert sum(total.values())==96 and total['held']==24 and total['wrong']==0
    assert total['correct'] * 100 > 95 * 72, 'Additional voices must exceed 95% on first attempts'
    assert revisions['correct'] == 12, 'Every complete change of mind must be understood'


if __name__ == '__main__':
    main()
