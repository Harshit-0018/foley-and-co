"""Signal features describe timing only. Never infer the sound source."""
import audioop
from foley import RATE, FRAME


def profile(pcm):
    width = FRAME * 2
    levels = [audioop.rms(pcm[i:i+width], 2) for i in range(0, len(pcm), width)]
    if not levels:
        return 'single', 0
    threshold = max(180, max(levels) * .16)
    last = -10
    count = length = longest = 0
    for i, value in enumerate(levels):
        if value < threshold:
            continue
        if i - last >= 4:
            count += 1
            length = 0
        length += 1
        longest = max(longest, length)
        last = i
    if longest >= 16:
        return 'sustained', count
    return ('rhythm' if count > 1 else 'single'), count


def transform(pcm, effect):
    if effect == 'natural':
        return pcm
    if effect == 'reverse':
        return audioop.reverse(pcm, 2)
    if effect == 'low':
        return audioop.ratecv(pcm, 2, 1, 6000, RATE, None)[0]
    if effect == 'echo':
        delay = int(.22 * RATE) * 2
        full = len(pcm) + 2 * delay
        out = bytes(full)
        for i, gain in enumerate((.64, .25, .11)):
            layer = bytes(i*delay) + audioop.mul(pcm, 2, gain)
            out = audioop.add(out, layer.ljust(full, b'\0'), 2)
        return out
    raise ValueError('Unknown effect')
