"""Offline radio rehearsal. Only synthetic speech is cached."""
import audioop
import functools
import subprocess
from foley import RATE, FRAME, decode, packets, knocks, mix

FORMAT = dict(encoding='audio/x-mulaw', sampleRate=RATE, channels=1)
WINDOW = 3 * RATE * 2
LINES = {
    'welcome': 'Felix here. Our sound crew missed the last train. Can you knock for us? Press one to sample three seconds, or two for a studio effect.',
    'retry': 'I missed that cue. Press one to try again, or two to borrow my sound.',
    'mystery': ('Midnight. Someone knocked from inside the locked piano.',
                'I lifted the lid. Inside lay a tiny invitation to my own funeral.'),
    'comedy': ('The mayor tapped on the door of the chicken coop.',
               'A hen answered. Sorry sir. Your appointment was for fry day.'),
    'fantasy': ('At sunrise the dragon tapped on the shell.',
                'Out stepped a very small knight, already demanding a rematch.')
}

@functools.lru_cache(maxsize=10)
def speak(line):
    # Only fixed script lines are passed to the filter.
    return subprocess.check_output([
        'ffmpeg', '-v', 'error', '-f', 'lavfi', '-i',
        f"flite=text='{line}':voice=kal", '-ar', str(RATE), '-ac', '1',
        '-f', 's16le', '-'], timeout=10)

def trim(pcm):
    """Retain cue timing and margins, reject silence and steady background."""
    width = FRAME * 2
    levels = [audioop.rms(pcm[i:i+width], 2) for i in range(0, len(pcm), width)]
    if not levels:
        return b''
    floor = sorted(levels)[len(levels)//5]
    gate = max(220, 3 * floor)
    hits = [i for i, value in enumerate(levels) if value >= gate]
    if not hits:
        return b''
    part = pcm[max(0, hits[0]-3)*width:(hits[-1]+7)*width]
    return audioop.mul(part, 2, min(8, 24000/audioop.max(part, 2)))

def render(genre, cue, voice=speak):
    first, last = LINES[genre]
    gap = bytes(RATE//2)
    # A quiet, decaying studio bell under the effect.
    bell = audioop.mul(knocks()[:1280], 2, .15)
    bed = (bell + bytes(len(cue)+len(gap)))[:len(cue)+len(gap)]
    return voice(first) + gap + mix(bed, cue, 800) + gap + voice(last)

class Call:
    def __init__(self, voice=speak):
        self.voice = voice
        self.sid = None
        self.genre = 'mystery'
        self.serial = 0
        self.close()
        self.state = 'new'

    def close(self):
        self.state = 'closed'
        self.buffer = self.cue = b''
        self.pending = None
        self.sid = None

    def send(self, event, **data):
        return dict(event=event, streamSid=self.sid, **data)

    def play(self, pcm):
        self.serial += 1
        self.pending = str(self.serial)
        self.state = 'playing'
        return [self.send('media', media={'payload': p}) for p in packets(pcm)] + [
            self.send('mark', mark={'name': self.pending})]

    def handle(self, msg):
        event = msg['event']
        if event == 'connected' and self.state == 'new':
            return []
        if event == 'start' and self.state == 'new':
            start = msg['start']
            if start['mediaFormat'] != FORMAT or not start['streamSid']:
                raise ValueError('Unsupported stream')
            self.sid = start['streamSid']
            return self.play(self.voice(LINES['welcome']))
        if not self.sid or msg.get('streamSid') != self.sid:
            raise ValueError('Wrong stream')
        if event == 'stop':
            self.close()
        elif event == 'mark':
            if self.pending and msg['mark']['name'] == self.pending:
                self.pending = None
                self.state = 'ready'
        elif event == 'dtmf':
            key = msg['dtmf']['digit']
            if key not in ('1','2','3','4','5','6','0'):
                return []
            out = [self.send('clear')] if self.pending else []
            self.pending = None
            self.buffer = b''
            self.state = 'ready'
            if key == '1':
                self.cue = b''
                self.state = 'recording'
            elif key == '0':
                self.cue = b''
            else:
                if key == '2':
                    self.cue = knocks()
                if key in ('4','5','6'):
                    self.genre = {'4':'mystery','5':'comedy','6':'fantasy'}[key]
                if self.cue:
                    out += self.play(render(self.genre, self.cue, self.voice))
            return out
        elif event == 'media' and self.state == 'recording':
            data = msg['media']['payload']
            if not isinstance(data, str) or len(data) > 4096:
                raise ValueError('Bad audio')
            self.buffer += decode([data])[:WINDOW-len(self.buffer)]
            if len(self.buffer) == WINDOW:
                self.cue = trim(self.buffer)
                self.buffer = b''
                if not self.cue:
                    return self.play(self.voice(LINES['retry']))
                return self.play(render(self.genre, self.cue, self.voice))
        return []
