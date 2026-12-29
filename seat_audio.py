"""Nell's non-musical Foley reply. Mono signed PCM, 8 kHz, 10 ms offsets."""
import audioop
import math
from struct import pack_into

from foley import RATE

STUDIO = (0, 30, 60)


def pattern(pcm):
    levels = [audioop.rms(pcm[i:i+160], 2) for i in range(0, len(pcm), 160)]
    peak = max(levels, default=0)
    if peak < .012*32768:
        return ()
    beats = []
    quiet, span = 20, 0
    for t, x in enumerate(levels):
        if x < max(.003*32768, .12*peak):
            quiet += 1
            span = 0
        elif x >= .27*peak:
            if quiet >= 5:
                if beats and t-beats[-1] < 13:
                    return ()
                beats.append(t)
            span += 1
            if span > 24:
                return ()
            quiet = 0
    if 2 <= len(beats) <= 4:
        return tuple(t-beats[0] for t in beats)
    return ()


def synth(ticks, end):
    """Leave a quiet gap before the next attack, even on close double taps."""
    bell = end == 'home'
    out = bytearray((ticks[-1]*80+2880)*2)
    for j, beat in enumerate(ticks):
        size = 2560 if bell else 560
        if j+1 < len(ticks):
            size = min(size, (ticks[j+1]-beat)*80-480)
        for i in range(size):
            t = i/RATE
            w = math.tau*t
            if bell:
                x = math.sin(w*830)+.38*math.sin(w*1723)+.17*math.sin(w*2470)
            else:
                x = math.sin(w*460)+.46*math.sin(w*1980)+.26*math.sin(w*960)
            v = .45*x*math.exp(-(11 if bell else 61)*t)*min(1, i/10, (size-i)/64)
            pack_into('<h', out, 2*(beat*80+i), round(v*32768))
    return bytes(out)


def exchange(cue, personal, beats, end):
    matched = personal and bool(beats)
    ticks = beats if matched else STUDIO
    held = matched and len(ticks) == 3 and ticks[2]-ticks[1] >= max(35, 1.55*ticks[1])
    sound = 'platform bell' if end == 'home' else 'transmitter clicks'
    if matched:
        label = ('That pause before your last tap. ' if held else '')+'Nell answers your rhythm with the '+sound+'.'
    else:
        label = ('I could not separate the taps. Try again with two to four. ' if personal else '')
        label += 'Nell uses the studio rhythm on the '+sound+'.'
    dry = audioop.mul(cue, 2, min(1, 26000/max(1, audioop.max(cue, 2))))
    return dry+bytes(2880)+synth(ticks, end)+bytes(1920), label
