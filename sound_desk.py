"""Deterministic 8 kHz cue treatments. These labels describe effects, not sources."""
import math
import struct

NOTES = {
    'rain': 'Hear that texture? Rain on the studio roof.',
    'sparks': 'One bright flash. Sparks scatter across the stage.',
    'applause': 'That burst became a whole audience.',
    'footsteps': 'Those beats are getting closer. Footsteps!',
    'silence': 'Hold your breath. Let the silence do the work.',
}


def choose(pcm, rhythm):
    if rhythm != 'unclear':
        return 'dry'
    frames = [struct.unpack_from('<80h', pcm, i) for i in range(0, len(pcm)-159, 160)]
    levels = [math.sqrt(sum(x*x for x in f)/80) / 32768 for f in frames]
    peak = max(levels, default=0)
    if peak < .012:
        return 'dry'
    flips = groups = active = 0
    last = -10
    for t, (level, frame) in enumerate(zip(levels, frames)):
        if level < peak*.2:
            continue
        groups += t-last >= 6
        last = t
        active += 1
        flips += sum((x < 0) != (y < 0) for x, y in zip(frame, frame[1:]))
    bright = flips / (79*active) >= .30
    if groups >= 4 and active <= groups*10:
        return 'applause' if bright else 'footsteps'
    if not bright or active > len(frames)*.88:
        return 'dry'
    if active >= 40:
        return 'rain'
    if groups == 1 and active <= 5:
        return 'sparks'
    if groups <= 2 and 6 <= active <= 24:
        return 'applause'
    return 'dry'


def print_effect(pcm, mode):
    """Scatter short copies of the loudest grain without extending the cue."""
    if mode == 'dry' or not pcm:
        return pcm
    if mode == 'silence':
        return bytes(len(pcm))
    samples = [x for x, in struct.iter_unpack('<h', pcm)]
    start = max(0, max(range(len(samples)), key=lambda i: abs(samples[i])) - 64)
    out = [x * (.68 if mode == 'rain' else .40) for x in samples]
    count, length = {'rain': (72,400), 'sparks': (5,700),
                     'applause': (36,800), 'footsteps': (4,1300)}[mode]
    for k in range(count):
        offset = int((k/count if mode == 'footsteps' else (k*.618034)%1)*len(out))
        speed = .68 if mode == 'footsteps' else 1+k*.23 if mode == 'sparks' else .8+(k%7)*.065
        low = 0
        for j in range(min(length, len(out)-offset)):
            i = start + int(j*speed)
            if i >= len(samples):
                break
            grain = samples[i]
            low += .35*(grain-low)
            if mode == 'footsteps':
                grain = low*(.7+k*.35)
            elif mode == 'rain':
                grain -= low
            out[offset+j] += grain*min(1,j/20)*(1-j/length)*(.24 if count>5 else .75)
    result = [int(max(-30801,min(30801,v))*min(1,(len(out)-i)/32)) for i,v in enumerate(out)]
    return struct.pack(f'<{len(out)}h', *result)
