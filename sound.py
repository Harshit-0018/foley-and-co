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


def trim(pcm):
    """Gate on frame energy, with a second path for full-window AC signals."""
    width = 2 * FRAME
    if not pcm:
        return b''
    pcm = audioop.bias(pcm, 2, -audioop.avg(pcm, 2))
    levels = [audioop.rms(pcm[i:i+width], 2) for i in range(0, len(pcm), width)]
    ranked = sorted(levels)
    floor = ranked[len(levels)//10]
    gate = max(160, 3*floor)
    # If no quiet reference exists, don't use the sound itself as the noise floor.
    if floor >= 450 and ranked[-1] < 3*floor:
        gate = max(180, floor//2)
    hits = [i for i,x in enumerate(levels) if x >= gate]
    if not hits:
        return b''
    clip = pcm[max(0,hits[0]-3)*width:(hits[-1]+7)*width]
    return audioop.mul(clip, 2, min(10, 24000/max(1,audioop.max(clip,2))))


def measure(pcm):
    shape, count = profile(pcm)
    width = FRAME*2
    levels = [audioop.rms(pcm[i:i+width],2) for i in range(0,len(pcm),width)]
    gate = max(180, max(levels,default=0)*.16)
    last, starts, peaks = -10, [], []
    for i,v in enumerate(levels):
        if v >= gate:
            if i-last >= 4:
                starts.append(20*i)
                peaks.append(v)
            peaks[-1] = max(peaks[-1],v)
            last = i
    gaps = [y-x for x,y in zip(starts,starts[1:])]
    timing = 'even'
    if gaps:
        if max(gaps)-min(gaps) >= 160:
            timing = 'pause'
        elif sum(gaps)/len(gaps) < 250:
            timing = 'quick'
        elif min(gaps) >= 480:
            timing = 'slow'
    accent = len(peaks)>1 and peaks[-1] > 1.55*peaks[0]
    return dict(shape=shape,count=count,gaps=gaps,timing=timing,accent=accent)


def reaction(facts, default):
    if facts['shape'] != 'rhythm':
        return default
    numbers = 'zero one two three four five six seven eight nine ten'.split()
    n = facts['count']
    word = numbers[n].capitalize() if n < len(numbers) else 'So many'
    if facts['accent']:
        return word+' beats. The last one was a warning!'
    if facts['timing'] == 'pause':
        return word+' beats. That pause gave away the secret code.'
    if facts['timing'] == 'quick':
        return word+' quick beats. Someone was running out of time!'
    if facts['timing'] == 'slow':
        return word+' slow beats. Someone was waiting for an answer.'
    return {2:'Two beats. An invitation, then a reply.',
            3:'Three beats. The secret password!',
            5:'Five beats. The countdown had begun.'}.get(n, word+' beats. A signal in the dark.')


def layer_mix(scene, layers, cue_start, cue_length):
    """Mix a looping bed and a single accent around the existing lead cue."""
    if not layers:
        return scene
    total = len(scene)
    lead = round(cue_start*RATE)*2
    end = lead + 2*round(cue_length*RATE)
    # Reserve headroom even for full-scale speech and simultaneous layers.
    result = audioop.mul(scene,2,.74)
    bed = layers.get('bed')
    if bed:
        # Alternate direction to avoid a jump between loop endpoints.
        cycle = bed + audioop.reverse(bed,2)
        loop = (cycle*(total//len(cycle)+1))[:total]
        track = (audioop.mul(loop[:lead],2,.09) + audioop.mul(loop[lead:end],2,.05)
                 + audioop.mul(loop[end:],2,.09))
        result = audioop.add(result,track,2)
    hit = layers.get('accent')
    if hit:
        at = max(0,min(end,total-len(hit)))
        result = audioop.add(result,(bytes(at)+audioop.mul(hit[:total],2,.17)).ljust(total,b'\0'),2)
    return result


def knock_onsets(pcm):
    """Mirror frontend/rhythm.mjs on decoded PCM before trimming or effects."""
    import math
    import struct
    width = RATE // 100 * 2
    levels = []
    for offset in range(0, len(pcm), width):
        frame = pcm[offset:offset + width]
        power = sum(x*x for x, in struct.iter_unpack('<h', frame))
        levels.append(math.sqrt(power / (len(frame)//2)) / 32768)
    peak = max(levels, default=0)
    quiet, beats = 20, []
    for t, level in enumerate(levels):
        if level < max(.003, .12*peak):
            quiet += 1
        elif level >= .27*peak:
            if quiet >= 5 and (not beats or t - beats[-1] >= 13):
                beats.append(t)
            quiet = 0
    return tuple(beats)


def knock_rhythm(pcm):
    beats = knock_onsets(pcm)
    if len(beats) != 3:
        return 'unclear'
    a, b, c = beats
    return 'held' if c-b >= max(35, 1.55*(b-a)) else 'regular'
