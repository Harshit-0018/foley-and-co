"""Local microphone endpointing for a stream of mono 8 kHz phone frames."""
import audioop
import base64
import re
from collections import deque
from studio import LINE13
from soundcast import ROLES, SCORE, seat_turn
from phone_play import redirect, route, story_choices
from speech import Listener, recognize_choice
from radio import prop_for
from foley import RATE, FRAME


# Only reversible, complete scene requests qualify for the fast path.
SCENE_REQUESTS = tuple('improvise a ' + name for name in (
    'submarine rescue', 'midnight train', 'forest secret', 'dragon tower',
    'courtroom trial', 'moon landing', 'floating bakery', 'puppet theatre'))


class SpeechWindow:
    def __init__(self, *, phrase_grace=False):
        self.phrase_grace = phrase_grace
        self.on_progress = None
        self.floor = 100
        self.reset()

    def reset(self):
        self.endpoint_ms = 0
        self.before = deque(maxlen=10)
        self.samples = []
        self.hot = self.quiet = 0
        self.preroll = 0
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
                    self.preroll = len(self.samples) - self.hot
                    self.before.clear()
                    yield 'interrupt',None
            else:
                self.samples.append(frame)
                self.quiet = 0 if active else self.quiet+1
                # On the Seat line, give a longer explanation room for a
                # natural pause. Preserve the short-command endpoint elsewhere.
                voiced = len(self.samples)-self.preroll-self.quiet
                limit = 21
                if self.phrase_grace:
                    # Let short fragments such as "do not" acquire their verb
                    # before committing the boundary. Keep normal commands fast.
                    if voiced < 28:
                        limit = 32
                    elif voiced >= 45:
                        limit = 29
                # Gate the very faint tail of a long Seat utterance after
                # 60 ms of inactivity. Keep every frame and the same endpoint.
                # Apply before both streaming and final recognition so only
                # identical PCM can reuse a provisional result.
                # For short commands retain the first 100 ms of the tail.
                # Ignore only the faintest residual after that point.
                long = voiced >= 60
                if (self.phrase_grace and voiced >= 28 and self.quiet >= (4 if long else 6)
                        and level <= (36 if long else 24)
                        and audioop.max(frame,2) <= (160 if long else 108)):
                    self.samples[-1] = bytes(size)
                if self.quiet >= limit or len(self.samples)-self.preroll >= 550:
                    audio = b''.join(self.samples)
                    self.endpoint_ms = self.quiet*20
                    self.samples = []
                    self.hot = self.quiet = 0
                    self.preroll = 0
                    yield 'utterance',audio
                elif self.on_progress and (len(self.samples)%4 == 0 or self.quiet in (3,6)):
                    # Start work during the pause. The endpoint itself is unchanged.
                    remaining = limit-self.quiet if self.quiet >= 3 else 0
                    self.on_progress(self.samples, remaining)


def respond(call, listener, audio):
    pcm = audioop.ratecv(audio,2,1,RATE,16000,None)[0]
    text = ''
    roles = tuple('cast '+role for role in ROLES)
    active = isinstance(call.custom, tuple) and call.custom[0] == SCORE['opening']
    directions = ('home','stay','go home','stay on air') if active else (
        *SCENE_REQUESTS, 'cast my sound','play the last seat')
    quick = roles + directions + ('cast step','cast footsteps')
    if isinstance(listener, Listener) and call.state == 'ready':
        try:
            text = recognize_choice(listener.model, pcm, quick)
            # A borderline ending needs the exact same words in both vocabularies.
            # No other action, including recording, qualifies for this recovery.
            if not text and active and recognize_choice(
                    listener.model, pcm, roles + directions, threshold=.60) == 'go home':
                if recognize_choice(listener.model, pcm, quick, threshold=.60) == 'go home':
                    text = 'go home'
            if text in ('cast step','cast footsteps'):
                text = 'cast steps'
        except (ValueError, OSError, RuntimeError):
            pass
    try:
        text = text or listener.transcribe(base64.b64encode(pcm).decode()).lower().strip()[:160]
    except (ValueError, OSError, RuntimeError):
        text = ''
    # Short telephone phrases can sound alike after mu-law compression.
    # Never grant destructive actions or consent from a constrained guess.
    if isinstance(listener, Listener) and text not in quick and 0 < len(text.split()) <= 5:
        choices = story_choices(call)
        if text not in choices and not re.search(
                r'\b(?:not|never|no|stop|cut|record|erase|forget|clear|add|make|use|improvise|take|change|help|replay|line|switch|turn|wait|actually|instead|do|please|felix)\b', text):
            try:
                text = recognize_choice(listener.model,pcm,choices) or text
            except (ValueError, RuntimeError, OSError):
                pass
    if not text:
        return call.say('I missed that. Try again, a little closer.')
    text = text.rstrip(' .!?')
    text = re.sub(r'\bmake the found of (?=rain|thunder|wind|footsteps|fire)', 'make the sound of ', text)
    if text.startswith('felix '):
        text = text[6:]
    if text in ("don't record me", "do not record me", "no recording", "i don't want to record"):
        return call.say('Press two to borrow studio knocks without making a sound.')
    # Only route explicit, non-destructive directions before open-ended rewrites.
    cue = re.sub(r'^(?:wait|hold on|actually)[, ]+', '', text)
    # At 8 kHz the recognizer can split “improvise” and confuse train / drain.
    # Only repair explicit scene requests and non-destructive retake controls.
    cue = re.sub(r'^(?:in|and|im) provi(?:de|se|ze|des) (?=(?:a |the )?\w)', 'improvise ', cue)
    cue = re.sub(r'^((?:improvise|take us to|set it in) (?:a |the )?midnight )drain$', r'\g<1>train', cue)
    cue = redirect(cue)
    seat = seat_turn(call, cue)
    if seat is not None:
        return seat
    result = route(call, cue)
    if result is not None:
        return result
    fork = re.fullmatch(r'(?:play |start )?line (?:13|thirteen)(?: (answer|trace))?', cue)
    if fork:
        return call.line13(fork[1])
    if isinstance(call.custom, tuple) and call.custom[0] == LINE13['opening']:
        pick = re.fullmatch(r'(answer|trace)(?: it| the call)?', cue)
        if pick:
            return call.line13(pick[1])
    if call.pitches:
        cue = re.sub(r'^(previous|another) (?:cake|tape)$', r'\g<1> take', cue)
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
    keep = re.fullmatch(r'keep (?:the |my )?([a-z]+),? (?:but )?(?:move|switch|take us|go|set it) (?:to|in) (.+)', cue)
    if keep and isinstance(call.custom, tuple):
        current = next((idea for idea, line in reversed(call.pitches) if line == call.custom[-1]), '')
        if prop_for(current) == keep[1]:
            return call.improvise((keep[2][:120] + ' with a ' + keep[1]), full=True)
    if cue in ('previous take', 'undo take', 'go back one take') and call.pitches:
        return call.direct('undo')
    if cue in ('another take', 'improvise again'):
        if not call.pitches or not isinstance(call.custom, tuple):
            return call.say('Give me a setting first. Say improvise a submarine rescue.')
        pitch = next((idea for idea, line in reversed(call.pitches) if line == call.custom[-1]), None)
        if pitch:
            return call.improvise(pitch, full=True)
        return call.say('Give me the setting again.')
    if text in ('replay','play it again','another ending','undo','stop','cut','help'):
        return call.direct({'play it again':'replay','another ending':'ending',
                            'cut':'stop'}.get(text,text))
    pitch = re.fullmatch(r'(?:imagine|put us in|move us to|what if we were in|improvise|set it in|make (?:this|it) a scene|take us to)(?: (.+))?', cue)
    short_scene = re.fullmatch(r'(?:a |the )?(?:submarine(?: rescue)?|midnight train|forest secret|bakery on a glacier)', cue)
    if pitch or short_scene:
        if not call.cue:
            return call.say('Press one to record your sound or two to borrow mine.')
        return call.improvise((pitch[1] or 'a submarine') if pitch else cue, full=True)
    if text.startswith(('rewrite ', 'make it about ', 'instead ', 'wait ', 'change the story ')):
        return call.improvise(text,full=True)
    if text.startswith(('make it ', 'add ', 'switch to ', 'try ')):
        # Never route untrusted speech to capture or erase.
        from director import directions
        choices = directions(text)
        if choices[0] not in ('erase','unknown','stock'):
            return call.direct(choices[0],choices[1:])
    if text in ('clear ambience','clear accent','clear reply','clear atmosphere') and call.cue:
        target = 'bed' if text.endswith(('ambience','atmosphere')) else 'accent'
        return call.handle(dict(event='layer',streamSid=call.sid,target=target,remove=True))
    if text in ('add ambience','record ambience','record accent','add accent','record atmosphere','record reply') and call.cue:
        return call.handle(dict(event='layer',streamSid=call.sid,
                                target='bed' if text.endswith(('ambience','atmosphere')) else 'accent'))
    return call.converse(text)
