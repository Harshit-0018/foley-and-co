"""Offline radio rehearsal. Only synthetic speech is cached."""
import audioop
import functools
import subprocess
from conversation import Dialogue
from director import Director, PLAYS, GENRES, WELCOME, directions
from foley import RATE, FRAME, decode, packets, knocks, mix
from sound import profile, transform

FORMAT = dict(encoding='audio/x-mulaw', sampleRate=RATE, channels=1)
WINDOW = 3 * RATE * 2


@functools.lru_cache(maxsize=96)
def speak(line):
    # Script only. Do not interpolate transcripts into a filter graph.
    if not all(ch.isalpha() or ch in ' .?!,' for ch in line):
        raise ValueError('Unexpected script punctuation')
    cast = {'mystery': 'awb', 'comedy': 'slt', 'fantasy': 'slt',
            'western': 'rms', 'space': 'awb'}
    voice = next((cast[key] for key, play in PLAYS.items()
                  if line in play.endings), 'kal16')
    return subprocess.check_output([
        'ffmpeg', '-v', 'error', '-f', 'lavfi', '-i',
        f"flite=text='{line}':voice={voice}", '-ar', str(RATE), '-ac', '1',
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


def compose(director, cue, voice, custom=None):
    shape, count = profile(cue)
    lines = director.lines(shape)
    if custom:
        lines = (*lines[:2], custom)
    opening, observation = map(voice, lines[:2])
    # Do not keep personalized narration in the shared script cache.
    ending = speak.__wrapped__(custom) if custom and voice is speak else voice(lines[2])
    gap = bytes(RATE // 2)
    clip = transform(cue, director.effect)
    bed = bytes(len(clip) + len(gap))
    start = (len(opening) + len(gap)) / (2 * RATE) + .1
    pcm = opening + gap + mix(bed, clip, 800) + gap + observation + gap + ending
    return pcm, dict(lines=lines, shape=shape, count=count, start=start,
                     duration=len(clip)/(2*RATE))


def render(genre, cue, voice=speak):
    return compose(Director(genre), cue, voice)[0]


class Call:
    def __init__(self, voice=speak, welcome=WELCOME, writer=None):
        self.writer = writer
        self.welcome = welcome
        self.voice = voice
        self.serial = 0
        self.close()
        self.state = 'new'

    @property
    def genre(self):
        return self.director.genre

    def erase(self):
        self.custom = None
        self.dialogue = Dialogue()
        self.history = []
        self.director = Director()
        self.buffer = self.cue = b''
        self.source = None
        self.info = {}

    def close(self):
        self.erase()
        self.state = 'closed'
        self.pending = self.sid = None

    def snapshot(self):
        d = self.director
        return dict(state=self.state, genre=d.genre, cue=bool(self.cue),
                    ai=self.writer is not None, generated=bool(self.custom),
                    title=PLAYS[d.genre].title, effect=d.effect, ending=d.ending,
                    takes=d.takes, canUndo=bool(self.history), source=self.source, info=self.info)

    def send(self, event, **data):
        return dict(event=event, streamSid=self.sid, **data)

    def play(self, pcm):
        self.serial += 1
        self.pending = str(self.serial)
        self.state = 'playing'
        return [self.send('media', media={'payload': p}) for p in packets(pcm)] + [
            self.send('mark', mark={'name': self.pending})]

    def say(self, line):
        self.info = {'lines': [line]}
        return self.play(self.voice(line))

    def perform(self, replay=False):
        pcm, self.info = compose(self.director, self.cue, self.voice, self.custom)
        if not replay:
            self.director.takes += 1
        return self.play(pcm)

    def converse(self, text):
        out = self.direct('stop')
        d = self.director
        shape, count = profile(self.cue) if self.cue else ('none', 0)
        context = (f'{PLAYS[d.genre].title}, {d.genre}. Effect: {d.effect}. '
                   f'Cue: {shape}. Audible groups: {count}. ')
        if self.cue:
            lines = d.lines(shape)
            context += 'Scene: ' + ' '.join((*lines[:2], self.custom or lines[2]))
        else:
            context += 'No cue yet. A desk knock or studio knocks can start the scene.'
        if not isinstance(text,str) or len(text)>240:
            raise ValueError('Invalid question')
        query = text.lower().strip(' ?.!,')
        if query in ('who are you','what is your name','tell me about yourself'):
            line = 'I am Felix, your radio director. You bring the sounds, I bring the trouble.'
            generated = False
        elif query.startswith(('what scene','which scene','what is the scene','what are we making','what is our scene')):
            line = f'We are staging {PLAYS[d.genre].title}. The genre is {d.genre}.'
            generated = False
        elif query.startswith(('what sound did','what did you hear','what is my cue','what was my cue')):
            line = (f'Your cue sounds like a {shape} sound. The effect is {d.effect}.'
                    if self.cue else 'No cue yet. Try tapping your desk.')
            generated = False
        else:
            line, generated = self.dialogue.reply(self.writer, text, context)
        self.info = dict(lines=[line], chat=True, conversational=generated,
                         heard=' '.join(text.split()), turns=len(self.dialogue.turns))
        # Never cache private responses in the shared narration cache.
        voice = speak.__wrapped__ if self.voice is speak else self.voice
        return out + self.play(voice(line))

    def improvise(self, note):
        if not isinstance(note, str) or len(note) > 160:
            raise ValueError('Invalid suggestion')
        if not self.cue:
            return self.direct('replay')
        out = self.direct('stop')
        d = self.director
        lines = d.lines(profile(self.cue)[0])
        ending = None
        if self.writer:
            try:
                ending = self.writer(d.genre, lines, note)
            except (ValueError, RuntimeError, OSError, TypeError, KeyError, IndexError):
                ending = None
        if ending and ending != self.custom:
            self.history = self.history[-7:] + [(d.genre, d.effect, d.ending, self.custom)]
            self.custom = ending
        out += self.perform()
        if not ending:
            self.info['fallback'] = True
        return out

    def direct(self, command, more=()):
        # Save only direction settings. Never retain superseded microphone audio.
        d = self.director
        previous = (d.genre, d.effect, d.ending, self.custom)
        if command in ('stock', 'capture'):
            self.history.clear()
            self.custom = None
        out = [self.send('clear')] if self.pending else []
        self.pending = None
        self.buffer = b''
        self.state = 'ready'
        if command == 'erase':
            self.erase()
        elif command == 'capture':
            self.source = None
            self.cue = b''
            self.info = {}
            self.state = 'recording'
        elif command == 'stop':
            pass
        elif command in ('memory', 'unknown', 'intro', 'help'):
            out += self.say(self.director.reply(command, bool(self.cue)))
        else:
            if command == 'stock':
                self.cue = knocks()
                self.source = 'studio'
            if command == 'undo':
                if not self.history:
                    return out + self.say('No earlier direction on this tape. Try a different genre.')
                d.genre, d.effect, d.ending, self.custom = self.history.pop()
            else:
                for action in (command, *more):
                    d.direct(action)
                if d.genre != previous[0] or d.ending != previous[2]:
                    self.custom = None
                if self.cue and command != 'stock' and previous != (d.genre, d.effect, d.ending, self.custom):
                    self.history = self.history[-7:] + [previous]
            if self.cue:
                out += self.perform(command == 'replay')
            elif command in ('ending', 'replay'):
                out += self.say(self.director.reply('empty', False))
            else:
                self.info = {}
        return out

    def handle(self, msg):
        event = msg['event']
        if event == 'connected' and self.state == 'new':
            return []
        if event == 'start' and self.state == 'new':
            start = msg['start']
            if (start['mediaFormat'] != FORMAT or not isinstance(start['streamSid'], str)
                    or not 1 <= len(start['streamSid']) <= 64):
                raise ValueError('Unsupported stream')
            self.sid = start['streamSid']
            return self.say(self.welcome)
        if not self.sid or msg.get('streamSid') != self.sid:
            raise ValueError('Wrong stream')
        if event == 'stop':
            self.close()
        elif event == 'mark':
            if self.pending and msg['mark']['name'] == self.pending:
                self.pending = None
                self.state = 'ready'
        elif event == 'chat':
            return self.converse(msg['text'])
        elif event == 'improvise':
            return self.improvise(msg.get('text',''))
        elif event == 'direction':
            text = msg['text']
            if isinstance(text, str) and text.lower().split()[:1] == ['improvise']:
                return self.improvise(text.strip()[9:].strip())
            command, *more = directions(text)
            return self.direct(command, more)
        elif event == 'dtmf':
            actions = {**GENRES, '1': 'capture', '2': 'stock', '3': 'replay',
                       '0': 'erase', '9': 'ending', '*': 'stop', '#': 'help'}
            command = actions.get(msg['dtmf']['digit'])
            if command:
                return self.direct(command)
        elif event == 'media' and self.state == 'recording':
            data = msg['media']['payload']
            if not isinstance(data, str) or len(data) > 4096:
                raise ValueError('Bad audio')
            self.buffer += decode([data])[:WINDOW-len(self.buffer)]
            if len(self.buffer) == WINDOW:
                self.cue = trim(self.buffer)
                self.buffer = b''
                if not self.cue:
                    return self.say(self.director.reply('retry', False))
                self.source = 'mic'
                self.director.misses = 0
                return self.perform()
        return []
