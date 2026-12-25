"""Local microphone endpointing for a stream of mono 8 kHz phone frames."""
import audioop
import base64
import re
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
    text = text.rstrip(' .!?')
    if text.startswith('felix '):
        text = text[6:]
    # Only route explicit, non-destructive directions before open-ended rewrites.
    cue = re.sub(r'^(?:wait|hold on|actually)[, ]+', '', text)
    effect = re.fullmatch(r'(?:sound effect|make it|add|use) (rain|sparks|applause|footsteps|silence|original sound|dry)', cue)
    if effect:
        if not call.cue:
            return call.say('Press one to record your sound or two to borrow mine.')
        call.treatment = 'dry' if effect[1] == 'original sound' else effect[1]
        return call.direct('replay')
    if cue in ('how did i do', 'how was my timing', 'what did you hear'):
        notes = {
            'held': 'You held back the third knock. That picked the second ending.',
            'regular': 'I heard three knocks. That picked the first ending.',
            'unclear': 'I kept your sound but could not count three clear knocks.',
        }
        note = notes.get(call.rhythm, 'Press one and knock three times for a timing note.')
        return call.say(note)
    role = re.fullmatch(
        r'(?:(?:make it|turn (?:them|my knocks) into|switch to|try) )?'
        r'(?:(?:a|the) )?(courtroom|trial|gavel|launch code|moon|piano|spoon|train)', cue)
    if role:
        genre = {'courtroom':'comedy', 'trial':'comedy', 'gavel':'comedy',
                 'launch code':'space', 'moon':'space', 'piano':'mystery',
                 'spoon':'fantasy', 'train':'western'}[role[1]]
        if not call.cue:
            return call.say('Press one to record your knocks or two to borrow mine.')
        return call.direct(genre)
    if text in ('replay','play it again','another ending','undo','stop','cut','help'):
        return call.direct({'play it again':'replay','another ending':'ending',
                            'cut':'stop'}.get(text,text))
    pitch = re.fullmatch(r'(?:improvise|set it in|make (?:this|it) a scene|take us to)(?: (.+))?', cue)
    if pitch:
        if not call.cue:
            return call.say('Press one to record your sound or two to borrow mine.')
        return call.improvise(pitch[1] or 'a submarine', full=True)
    if text.startswith(('rewrite ', 'make it about ', 'instead ', 'wait ', 'change the story ')):
        return call.improvise(text,full=True)
    if text.startswith(('make it ', 'add ', 'switch to ', 'try ')):
        # Never route untrusted speech to capture or erase.
        from director import directions
        choices = directions(text)
        if choices[0] not in ('erase','unknown','stock'):
            return call.direct(choices[0],choices[1:])
    if text in ('add ambience','record ambience','record accent','add accent') and call.cue:
        return call.handle(dict(event='layer',streamSid=call.sid,
                                target='bed' if 'ambience' in text else 'accent'))
    return call.converse(text)
