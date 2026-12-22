"""Offline phone audio probe. Python 3.12. No network or microphone access."""
import audioop
import base64
import math
import struct
import wave

RATE = 8000
FRAME = 160

def packets(pcm):
    raw = audioop.lin2ulaw(pcm, 2)
    for i in range(0, len(raw), FRAME):
        yield base64.b64encode(raw[i:i+FRAME]).decode('ascii')

def decode(payloads):
    return audioop.ulaw2lin(b''.join(base64.b64decode(p, validate=True)
                                     for p in payloads), 2)

def bursts(pcm, threshold=800):
    """Return approximate transient onsets in seconds, not sound labels."""
    active = False
    starts = []
    for i in range(0, len(pcm), FRAME * 2):
        loud = audioop.rms(pcm[i:i+FRAME*2], 2) > threshold
        if loud and not active:
            starts.append(i / (2 * RATE))
        active = loud
    return starts

def mix(bed, clip, offset):
    if offset < 0 or offset * 2 + len(clip) > len(bed):
        raise ValueError('Clip outside scene')
    layer = (bytes(offset * 2) + clip).ljust(len(bed), b'\0')
    return audioop.add(audioop.mul(bed, 2, .3), audioop.mul(layer, 2, .65), 2)

def knocks():
    samples = [0] * RATE
    for start in (800, 3200, 5600):
        for n in range(640):
            samples[start+n] = int(22000*math.exp(-n/150)*math.sin(n*.44))
    return struct.pack('<8000h', *samples)

def scene():
    bed = struct.pack('<16000h', *(int(2400*math.sin(n*.18)) for n in range(16000)))
    return decode(packets(mix(bed, decode(packets(knocks())), RATE//2)))

if __name__ == '__main__':
    with wave.open('probe.wav','wb') as out:
        out.setparams((1,2,RATE,0,'NONE','NONE'))
        out.writeframes(scene())
    print('Burst times (seconds):', bursts(scene()))
