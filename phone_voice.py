"""Local microphone endpointing for a stream of mono 8 kHz phone frames."""
import audioop
import base64
from collections import deque
from foley import RATE, FRAME


class SpeechWindow:
    def __init__(self):
        self.floor = 100
        self.reset()

    def reset(self):
        self.before = deque(maxlen=10)
        self.samples = []
        self.hot = self.quiet = 0
        self.tail = b''

    def push(self, pcm):
        self.tail += pcm
        size = FRAME*2
        while len(self.tail) >= size:
            frame,self.tail = self.tail[:size],self.tail[size:]
            level = audioop.rms(frame,2)
            active = level > max(300,self.floor*3)
            if not self.samples:
                self.before.append(frame)
                if not active:
                    self.floor = .95*self.floor+.05*level
                self.hot = self.hot+1 if active else 0
                if self.hot >= 3:
                    self.samples = list(self.before)
                    self.before.clear()
                    yield 'interrupt',None
            else:
                self.samples.append(frame)
                self.quiet = 0 if active else self.quiet+1
                if self.quiet >= 25 or len(self.samples)>=550:
                    audio = b''.join(self.samples)
                    self.samples = []
                    self.hot = self.quiet = 0
                    yield 'utterance',audio


def respond(call, listener, audio):
    pcm = audioop.ratecv(audio,2,1,RATE,16000,None)[0]
    try:
        text = listener.transcribe(base64.b64encode(pcm).decode()).lower().strip()[:160]
    except (ValueError, OSError, RuntimeError):
        text = ''
    if not text:
        return call.say('I missed that. Try again, a little closer.')
    if text.startswith('felix '):
        text = text[6:]
    if text in ('replay','play it again','another ending','undo','stop','cut','help'):
        return call.direct({'play it again':'replay','another ending':'ending',
                            'cut':'stop'}.get(text,text))
    if text.startswith(('rewrite ', 'make it about ', 'instead ', 'wait ', 'change the story ')):
        return call.improvise(text,full=True)
    if text.startswith(('make it ', 'add ', 'switch to ', 'try ', 'improvise ')):
        # Never route untrusted speech to capture or erase.
        from director import directions
        choices = directions(text)
        if text.startswith('improvise '):
            return call.improvise(text[10:])
        if choices[0] not in ('erase','unknown','stock'):
            return call.direct(choices[0],choices[1:])
    if text in ('add ambience','record ambience','record accent','add accent') and call.cue:
        return call.handle(dict(event='layer',streamSid=call.sid,
                                target='bed' if 'ambience' in text else 'accent'))
    return call.converse(text)
