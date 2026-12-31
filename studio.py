"""Offline radio rehearsal. Only synthetic speech is cached."""
import time
import json
from pathlib import Path
import audioop
import radio
import functools
import re
import subprocess
from conversation import Dialogue
from story_editor import StudioScene, studio_scene
from director import cue_line, Director, PLAYS, GENRES, WELCOME, directions
from foley import RATE, FRAME, decode, packets, knocks, mix
from sound_desk import NOTES, choose, print_effect
from seat_dialogue import Memory
from seat_audio import exchange
from sound import knock_rhythm, profile, transform, trim, measure, reaction, layer_mix

LINE13 = json.loads(Path(__file__).with_name("line13.json").read_text())
FORMAT = dict(encoding='audio/x-mulaw', sampleRate=RATE, channels=1)
WINDOW = 3 * RATE * 2


@functools.lru_cache(maxsize=96)
def speak(line):
    # Strip apostrophes at the Flite boundary, keeping them in the transcript.
    line = line.replace("'", "")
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


def observation(genre, facts, rhythm, treatment='dry'):
    if treatment in NOTES:
        return NOTES[treatment]
    if rhythm is None:
        return cue_line(genre, facts)
    role = {'mystery': 'our secret knock', 'comedy': 'the courtroom gavel',
            'fantasy': 'a tiny spoon', 'western': 'the station clock',
            'space': 'a launch code'}[genre]
    lead = {'held': 'That pause before the third beat!',
            'regular': 'Three knocks!', 'unclear': 'Listen.'}[rhythm]
    return f'{lead} That sound is {role}.'


def compose(director, cue, voice, custom=None, layers=None, rhythm=None, treatment='dry'):
    facts = measure(cue)
    first, middle, last = director.lines(facts['shape'])
    middle = observation(director.genre, facts, rhythm, treatment)
    lines = (first, middle, custom or last)
    if isinstance(custom, tuple):
        lines = custom
    private_voice = speak.__wrapped__ if voice is speak else voice
    opening, response, ending = [
        (private_voice if custom else voice)(line) for line in lines]
    gap = bytes(RATE // 2)
    clip = print_effect(transform(cue, director.effect), treatment)
    bed = bytes(len(clip) + len(gap))
    start = (len(opening) + len(gap)) / (2 * RATE) + .1
    pcm = opening + gap + mix(bed, clip, 800) + gap + response + gap + ending
    duration = len(clip)/(2*RATE)
    pcm = layer_mix(pcm, layers, start, duration)
    scale = 2 * RATE
    reveal = (len(pcm)-len(ending))/scale
    return pcm, dict(lines=lines, **facts, start=start, duration=duration,
                     response=reveal-(len(gap)+len(response))/scale, reveal=reveal)


def render(genre, cue, voice=speak):
    return compose(Director(genre), cue, voice)[0]


def warm_studio(voice):
    """Pre-render only the public welcome and the default studio-knocks script."""
    fixed = {WELCOME: voice(WELCOME)}

    def prepare(line):
        fixed[line] = voice(line)
        return fixed[line]

    compose(Director(), knocks(), prepare)

    def narrate(line):
        # Never add caller-specific lines to the process-wide dictionary.
        return fixed[line] if line in fixed else voice(line)

    return narrate


class Call:
    def __init__(self, voice=speak, welcome=WELCOME, writer=None):
        self.rhythm_endings = False
        self.defer_render = False
        self.on_opening = None
        self.writer = writer
        self.welcome = welcome
        self.engine = voice
        self.voice = speak if voice is speak else self.narrate
        self.serial = 0
        self.close()
        self.state = 'new'

    def narrate(self, line):
        if line not in self._audio:
            try:
                started = time.monotonic()
                self._audio[line] = self.engine(line)
                if hasattr(self, 'turn_stats'):
                    self.turn_stats['narration_ms'] += round(1000*(time.monotonic()-started))
            except (ValueError, RuntimeError, OSError):
                return speak.__wrapped__(line)
            if len(self._audio) > 20:
                self._audio.pop(next(iter(self._audio)))
        return self._audio[line]

    @property
    def genre(self):
        return self.director.genre

    def erase(self):
        self.seat = Memory()
        self.take_gap = False
        self._audio = {}
        self.layers = {}
        self.target = 'lead'
        self.custom = None
        self.dialogue = Dialogue()
        self.history = []
        self.pitches = []
        self.director = Director()
        self.treatment = 'dry'
        self.rhythm = None
        self.buffer = self.cue = b''
        self.source = None
        self.info = {}

    def close(self):
        self.erase()
        self.state = 'closed'
        self.pending = self.sid = None

    @property
    def persona(self):
        if self.state == 'recording':
            return 'Listening'
        if self.director.misses:
            return 'Encouraging'
        if self.custom or self.layers:
            return 'Proud'
        if self.cue and measure(self.cue)['timing'] == 'quick':
            return 'Excited'
        return 'Curious'

    def snapshot(self):
        d = self.director
        return dict(state=self.state, genre=d.genre, cue=bool(self.cue),
                    ai=self.writer is not None, generated=bool(self.custom) and not isinstance(self.custom,StudioScene),
                    adapted=isinstance(self.custom,StudioScene),
                    fullStory=isinstance(self.custom,tuple), layers=list(self.layers),
                    persona=self.persona, neural=self.engine is not speak,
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

    def say(self, line, *, prefix=b''):
        if self.defer_render:
            return [('say', line)]
        self.info = {'lines': [line]}
        voice = speak.__wrapped__ if self.seat.role and self.voice is speak else self.voice
        return self.play(prefix+voice(line))

    def perform(self, replay=False):
        if self.defer_render:
            return [('perform', replay)]
        pcm, self.info = compose(self.director, self.cue, self.voice, self.custom, self.layers, self.rhythm, self.treatment)
        if self.seat.choice and isinstance(self.custom, tuple):
            from soundcast import SCORE
            if self.custom[0] == SCORE['opening'] and self.custom[-1] == SCORE[self.seat.choice]:
                pair, label = exchange(self.cue, self.source == 'mic', self.seat.beats, self.seat.choice)
                voice = speak.__wrapped__ if self.voice is speak else self.voice
                pcm += bytes(2880)+pair+voice(label)
        if self.rhythm_endings:
            self.info['treatment'] = self.treatment
        if self.rhythm:
            self.info['rhythm'] = self.rhythm
        if not replay:
            self.director.takes += 1
        return self.play(pcm)

    def line13(self, choice=None):
        """Run an authored fork without treating it as model output."""
        if not self.cue:
            self.cue = knocks()
            self.source = 'studio'
        rhythm = self.rhythm or 'regular'
        key = choice or 'choice'
        if choice and rhythm != 'regular':
            key = rhythm + choice.capitalize()
        self.treatment = 'dry'
        self.director.effect = Director().effect
        continuing = isinstance(self.custom, tuple) and self.custom[0] == LINE13['opening']
        self.custom = StudioScene((LINE13['opening'], LINE13[rhythm], LINE13[key]))
        if choice and continuing:
            return self.say(LINE13[key])
        return self.perform()

    def converse(self, text):
        out = self.direct('stop')
        d = self.director
        shape, count = profile(self.cue) if self.cue else ('none', 0)
        context = (f'{PLAYS[d.genre].title}, {d.genre}. Effect: {d.effect}. '
                   f'Cue: {shape}. Audible groups: {count}. ')
        if getattr(self, 'seat_entry', False):
            context = f'The Last Seat. Nell is holding the train. Cue: {shape}. Audible groups: {count}. '
        if self.cue:
            lines = d.lines(shape)
            lines = (lines[0],observation(d.genre, measure(self.cue), self.rhythm, self.treatment),lines[2])
            script = self.custom if isinstance(self.custom,tuple) else (*lines[:2],self.custom or lines[2])
            context += 'Scene: ' + ' '.join(script)
            context += f' Mood: {self.persona}. Tracks: {list(self.layers)}.'
        else:
            context += 'No cue yet. A desk knock or studio knocks can start the scene.'
        if not isinstance(text,str) or len(text)>240:
            raise ValueError('Invalid question')
        query = text.lower().strip(' ?.!,')
        if query in ('what object did i mention', 'what prop did i mention', 'what object did i say',
                     'what was my prop', 'what prop did i say'):
            # Retrieve only safe prop names from the caller's own recent turns.
            # Never quote a prompt, or credit the caller with a suggestion from Felix.
            prop = None
            for user, _ in reversed(self.dialogue.turns):
                matches = re.findall(r'\b(?:cup|glass|mug|pencil|spoon|bottle|jar|paper|box|rice|'
                                     r'cardboard|shoes?|keys?|bell|coin|book|pot|pan|drum|plate)\b', user.lower())
                if matches:
                    prop = matches[-1]
                    break
            line = 'You mentioned the '+prop+'.' if prop else 'Remind me which prop you have handy.'
            generated = False
        elif query in ('who are you','what is your name','tell me about yourself'):
            line = 'I am Felix, your radio director. You bring the sounds, I bring the trouble.'
            generated = False
        elif query in ('who is nell','why do you collect sounds','why the train'):
            line = 'Nell is my sister. She drives the night train. I kept the station open so she could always find my voice.'
            generated = False
        elif query in ('i am nervous','i am scared','i am worried','i feel nervous'):
            line = 'We can go slowly. Nothing goes on air. Want to borrow my knocks?'
            generated = False
        elif query.startswith(('what scene','which scene','what is the scene','what are we making','what is our scene')):
            line = ('We are staging The Last Seat. Nell is holding the train.'
                    if getattr(self, 'seat_entry', False)
                    else f'We are staging {PLAYS[d.genre].title}. The genre is {d.genre}.')
            generated = False
        elif query in ('why that sound','why those knocks','why did you choose that','what does my sound mean','what does the sound mean','what does my cue mean'):
            if self.cue:
                line = observation(d.genre, measure(self.cue), self.rhythm, self.treatment) if not isinstance(self.custom,tuple) else self.custom[1]
            else:
                line = 'Give me a sound first. I will find it a part.'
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

    def improvise(self, note, full=False):
        if not isinstance(note, str) or len(note) > 160:
            raise ValueError('Invalid suggestion')
        if not self.cue:
            return self.direct('replay')
        out = self.direct('stop')
        d = self.director
        lines = d.lines(profile(self.cue)[0])
        lines = (lines[0],observation(d.genre, measure(self.cue), self.rhythm, self.treatment),lines[2])
        ending = None
        facts = measure(self.cue)
        signal = reaction(facts, lines[1])
        if self.treatment != 'dry':
            signal = NOTES[self.treatment]
        elif self.rhythm == 'held':
            signal = 'Three beats. A long pause before the third beat.'
        row = radio.setting(note) if full and self.rhythm_endings else None
        # Keep the original three-field studio API for writers without a payoff method.
        if row and (self.writer is None or hasattr(type(self.writer), 'payoff')):
            beat = radio.consequence(row, self.rhythm, self.treatment)
            prop = radio.prop_for(note)
            opening = row['opening']
            if prop:
                setup, change = radio.PROPS[prop][:2]
                opening += ' ' + setup
                beat += ' ' + change
            # Only stream an immutable prefix. Layers change the mix and a failed
            # retake may replay an earlier cut, so those stay on the atomic path.
            if self.on_opening and self.writer and not self.layers and not self.custom and self.voice is not speak:
                self.on_opening(self.voice(opening))
            recent = [line for _, line in self.pitches]
            line = None
            if self.writer:
                try:
                    line = self.writer.payoff(note, row, beat, recent)
                except (ValueError, RuntimeError, OSError, TypeError, KeyError, IndexError):
                    if self.custom:
                        out += self.perform()
                        self.info['fallback'] = True
                        return out
            if line:
                ending = (opening, beat, line)
            else:
                ending = StudioScene((opening, beat, radio.fallback(row, recent, self.rhythm == 'held', prop)))
        elif self.writer:
            try:
                if full:
                    ending = self.writer.story(d.genre,PLAYS[d.genre].title,signal,note)
                else:
                    ending = self.writer(d.genre,lines,note)
            except (ValueError, RuntimeError, OSError, TypeError, KeyError, IndexError):
                ending = None
            else:
                if full and not ending:
                    ending = studio_scene(d.genre,signal,note)
        if full and not ending and self.custom is None and self.rhythm_endings:
            ending = studio_scene(d.genre,signal,note)
        if ending and ending != self.custom:
            self.history = self.history[-7:] + [(d.genre, d.effect, d.ending, self.custom)]
            self.custom = ending
            if full and isinstance(ending, tuple):
                # Replace rather than mutate so abandoned voice jobs cannot affect the call.
                self.pitches = self.pitches[-4:] + [(note, ending[-1])]
        out += self.perform()
        if full and isinstance(ending, tuple):
            self.info['source'] = ('Story desk' if isinstance(ending, StudioScene)
                                   else 'AI + cue' if row and hasattr(type(self.writer), 'payoff') else 'AI')
        if not ending or isinstance(ending, StudioScene):
            self.info['fallback'] = True
        return out

    def direct(self, command, more=()):
        # Save only direction settings. Never retain superseded microphone audio.
        d = self.director
        previous = (d.genre, d.effect, d.ending, self.custom)
        if command in ('stock','capture'):
            self.treatment = 'dry'
            self.rhythm = None
            self.target = 'lead'
            self.layers.clear()
            self.history.clear()
            self.pitches = []
            self._audio.clear()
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
                if self.rhythm_endings:
                    d.ending = 0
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
        elif event == 'layer':
            target = msg.get('target')
            if target not in ('bed','accent') or not self.cue:
                return []
            out = self.direct('stop')
            if msg.get('remove'):
                self.layers.pop(target,None)
                return out + self.perform()
            self.target = target
            self.state = 'recording'
            return out
        elif event == 'chat':
            return self.converse(msg['text'])
        elif event == 'story':
            return self.improvise(msg.get('text',''),full=True)
        elif event == 'improvise':
            return self.improvise(msg.get('text',''))
        elif event == 'direction':
            text = msg['text']
            if isinstance(text,str) and text.lower().startswith(('rewrite ', 'make it about ', 'change the story ')):
                return self.improvise(text,full=True)
            if isinstance(text, str) and text.lower().split()[:1] == ['improvise']:
                return self.improvise(text.strip()[9:].strip())
            command, *more = directions(text)
            if self.cue and command == 'unknown' and self.writer and text.lower().startswith(('wait ', 'instead ')):
                return self.improvise(text,full=True)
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
                raw = self.buffer
                clip = trim(raw)
                self.buffer = b''
                if not clip:
                    return self.say(self.director.reply('retry', False))
                if self.target == 'lead':
                    self.cue = clip
                    self.source = 'mic'
                    if self.rhythm_endings:
                        self.rhythm = knock_rhythm(raw)
                        self.treatment = choose(raw, self.rhythm)
                        self.director.ending = int(self.rhythm == 'held')
                else:
                    self.layers[self.target] = clip
                self.director.misses = 0
                return self.perform()
        return []
