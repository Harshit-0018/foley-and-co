"""The Last Seat on the repeat line and its offline rehearsal."""
import asyncio
import audioop
import base64
import time
from dataclasses import replace
from seat_dialogue import NEGATIVE, UNCERTAIN, interpret, normalize, CLARIFY, IMAGES, INTENT
from contextlib import aclosing

from rehearsal_stream import RehearsalStream
from soundcast import SCORE, cast_lines, seat_turn, suggest
from speech import Listener, PartialTranscript, recognize_choice
from studio import RATE

WELCOME = 'Felix here, your AI director. Nell is holding my train. I process speech live.'
OPTIONS = 'Press one to record three seconds of taps. Say borrow or press two for studio knocks. Zero erases.'
OFFER = 'Use my studio knocks without recording. Say borrow or press two.'
CHOICE = 'Should I go home or stay on air? Say home or stay. Five for home, six to stay.'
RETRY = 'I missed the taps. Press one to record again, or two for studio knocks.'
ERASED = 'Take erased. Listening off. Press two for studio knocks, or pound to listen again.'
GOODBYE = 'The train is leaving. Thanks for stopping by the studio.'
REPAIR = 'I lost that line. Try again or press zero to erase.'
FIXED = (*cast_lines('steps', False), CLARIFY, SCORE['opening'], SCORE['home'], SCORE['stay'], WELCOME, OPTIONS, OFFER, CHOICE, RETRY, ERASED, GOODBYE)


def cast(call, borrowed=False):
    if borrowed:
        call.erase()
    role = suggest(call.cue) if call.cue else None
    return seat_turn(call, 'cast ' + (role or 'steps'))


def alternate_choice(model, pcm):
    """Retry short unclear commands at two rates. Require the same full phrase."""
    choices = ('go home', 'stay on air', 'stay', 'home', 'do not go home', 'do not stay',
               'take the train', 'home or stay', 'not', 'no', 'never', 'maybe')
    first = None
    for rate in (13120, 19840):
        sample = audioop.ratecv(pcm, 2, 1, 16000, rate, None)[0]
        result = recognize_choice(model, bytes(6400)+sample+bytes(9600), choices, threshold=.78)
        if result not in ('go home', 'stay on air', 'take the train'):
            return ''
        if first is not None and result != first:
            return ''
        first = result
    return first


ENDINGS = ('go home', 'stay on air', 'home', 'stay')
REFUSALS = ('do not go home', 'do not stay')


class SeatDecoder:
    """One provisional result per utterance. Only reuse an exact audio match."""
    SHORT_LIMIT = 54_400  # 1.7 seconds at 16 kHz, signed 16-bit

    def __init__(self, model, short_model=None):
        self.model = model
        self.open = PartialTranscript(short_model or model)
        self.expected = self.result = None
        self.attempted = False
        self.latest = None

    def advance(self, pcm, complete):
        if self.expected is not None:
            if self.expected.startswith(pcm):
                return
            # A breath, correction or continued speech invalidates the prediction.
            self.expected = self.result = None
            self.open = PartialTranscript(self.model)
        if len(pcm) > self.SHORT_LIMIT and self.open.model is not self.model:
            self.open = PartialTranscript(self.model)
        if complete and not self.attempted:
            self.attempted = True
            raw = self.open.feed(pcm, final=True)
            narrow = recognize_choice(self.model, bytes(6400)+pcm+bytes(9600), ENDINGS+REFUSALS)
            self.result = raw, narrow
            self.expected = pcm
        else:
            self.open.feed(pcm)

    def finish(self, pcm):
        if self.expected == pcm:
            return self.result
        decoder = self.open
        if self.expected is not None or (len(pcm)>self.SHORT_LIMIT and decoder.model is not self.model):
            decoder = PartialTranscript(self.model)
        return decoder.feed(pcm, final=True), None


def seat_voice(call, listener, audio):
    """Only reversible choices use constrained recognition. No speech starts capture."""
    started = time.monotonic()
    previous_topic = call.seat.pending_topic
    if previous_topic:
        call.seat = replace(call.seat, pending_topic='')
    pcm = audioop.ratecv(audio, 2, 1, RATE, 16000, None)[0]
    choices = ENDINGS if call.cue else ('borrow', 'borrow yours')
    try:
        decoder = getattr(call, 'partial_transcript', None)
        call.partial_transcript = None
        if decoder:
            raw, narrow = decoder.finish(pcm)
        else:
            raw, narrow = listener.transcribe(base64.b64encode(pcm).decode()), None
        text = raw.lower().strip(' .!,')
        if isinstance(listener, Listener):
            negatives = REFUSALS if call.cue else ('do not borrow',)
            if narrow is None or not call.cue:
                narrow = recognize_choice(listener.model, bytes(6400)+pcm+bytes(9600), choices+negatives)
            if not narrow and call.cue and text == 'no known' and len(pcm) < 48000:
                # Shift the frame boundary, keeping the same refusal grammar and threshold.
                narrow = recognize_choice(listener.model, bytes(3360)+pcm+bytes(6400), choices + negatives)
            if not narrow and call.cue and len(pcm) <= 80000 and len(text.split()) <= 6:
                aliases = ('take the train', 'catch the train', 'keep broadcasting',
                           'i think you should go home', 'i think you should stay')
                narrow = recognize_choice(listener.model, pcm, choices + aliases + negatives)
            # An alternative pronunciation can rescue a short miss. A longer
            # sentence, a refusal or a question must never be reduced to a guess.
            if (not narrow and call.cue and 0 < len(text.split()) <= 2 and len(pcm) < 60000
                    and not INTENT.search(text) and not NEGATIVE.search(text)
                    and not UNCERTAIN.search(text) and '?' not in text
                    and text not in ('stop', 'cut', 'replay', 'erase', 'help', 'record', 'borrow')):
                narrow = alternate_choice(listener.model, pcm)
            if narrow in negatives:
                return call.say(CLARIFY if call.cue else OFFER)
            if narrow:
                # Never discard a longer utterance, a refusal or a conflicting choice.
                full = normalize(text)
                decision = interpret(text) if call.cue else None
                if decision is not None:
                    if decision[0] != interpret(narrow)[0]:
                        return call.say(CLARIFY)
                elif full == 'no known' and narrow == 'go home' and len(pcm) < 48000:
                    # Telephone homophone with no choice word in the open pass.
                    text = narrow
                elif NEGATIVE.search(full) or UNCERTAIN.search(full) or '?' in text:
                    return call.say(CLARIFY if call.cue else OFFER)
                elif len(full.split()) <= len(narrow.split()) and len(pcm) < 64000:
                    text = narrow
    except (ValueError, OSError, RuntimeError):
        text = ''
    finally:
        if hasattr(call, 'turn_stats'):
            call.turn_stats['recognition_finish_ms'] = round(1000*(time.monotonic()-started))
    if text in ('borrow', 'borrow yours', 'borrow knocks', 'studio knocks', 'use yours'):
        if not call.cue:
            return cast(call, borrowed=True)
        return call.say('Press two to replace this take with studio knocks.')
    if not text or not call.cue:
        return call.say(CHOICE if call.cue else OFFER)
    if text in ('stop', 'cut'):
        return call.direct('stop')
    if text in ('replay', 'play it again'):
        return call.perform(replay=True)
    if text in ('erase', 'forget', 'delete', 'erase my take'):
        return call.say('Press zero to erase this take and turn listening off.')
    if text in ('help', 'record', 'record my sound', 'record ambience'):
        return call.say('One records three seconds. Two borrows. Zero erases. '+CHOICE)
    decision = interpret(text)
    if previous_topic and decision and decision[0] and not decision[1]:
        call.seat = replace(call.seat, pending_topic=previous_topic)
    if decision is None and ' because ' in text and not NEGATIVE.search(text):
        words = normalize(text.split(' because ', 1)[1]).split()
        # Hold one safe keyword for one clarification, never a raw transcript.
        topic = next((w for w in words if any(w in keys.split() for keys, _, _ in IMAGES)), '')
        if topic:
            call.seat = replace(call.seat, pending_topic=topic)
            return call.say('I heard the part about '+topic+'. '+CLARIFY)
    if not text.startswith(('seat ', 'cast ')) or (text.startswith('cast ') and len(text.split()) == 2):
        events = seat_turn(call, text)
        if events is not None:
            return events
    if len(text) > 160 or text.startswith(('seat ', 'cast ')):
        return call.say(CHOICE)
    if isinstance(listener, Listener) and not text.startswith((
            'who ', 'what ', 'when ', 'how ', 'why ', 'where ', 'can ', 'tell ', 'i am ')):
        return call.say(CHOICE)
    # Keep free questions on the current take. Never dispatch studio commands.
    return call.converse(text)


class SeatStream(RehearsalStream):
    idle_seconds = 8

    def __init__(self, call, listener):
        super().__init__(call, listener)
        self.window.phrase_grace = True
        self.first_output_timeout = 1.55
        self.partial = self.feeding = None
        self.unconfirmed = None
        self.sent_at = None
        if isinstance(listener, Listener):
            self.window.on_progress = self.progress
        self.call.welcome = WELCOME
        self.call.seat_entry = True
        self.voice_turn = seat_voice
        self.disclosed = False
        self.deadline = None
        self.hinted = False
        self.erased = False

    def progress(self, frames, remaining=0):
        # Only the event loop touches latest. Coalesce updates during a slow
        # feed so the worker can catch up immediately without an audio backlog.
        if self.partial is None:
            short = getattr(self.listener,'short_model',None) if self.call.cue else None
            self.partial = SeatDecoder(self.listener.model, short)
        decoder = self.partial
        decoder.latest = (b''.join(frames), remaining)
        if self.feeding and not self.feeding.done():
            return

        async def feed():
            try:
                while decoder.latest is not None:
                    audio, padding = decoder.latest
                    decoder.latest = None
                    # Only speculate over digital silence. Never send the
                    # provisional result to the renderer or story state.
                    predict = bool(self.call.cue and padding and not decoder.attempted
                                   and len(audio)+padding*320 <= 32000
                                   and audio.endswith(bytes(3*320)))
                    if predict:
                        audio += bytes(padding*320)
                    pcm = audioop.ratecv(audio,2,1,RATE,16000,None)[0]
                    if decoder.expected is not None and decoder.expected.startswith(pcm):
                        continue
                    if not predict and decoder.expected is None and len(pcm)<decoder.open.offset+4000:
                        continue
                    await self.run_native(decoder.advance, pcm, predict)
            except (OSError, RuntimeError, ValueError):
                if self.partial is decoder:
                    self.partial = None

        self.feeding = asyncio.create_task(feed())

    async def render_voice(self, draft, audio, send, began, seat_cue=None):
        draft.turn_stats = dict(recognition_finish_ms=0, decision_ms=0, narration_ms=0)
        if self.feeding:
            try:
                async with asyncio.timeout(self.first_output_timeout):
                    await self.feeding
                draft.partial_transcript = self.partial
            finally:
                self.partial = self.feeding = None
        return await super().render_voice(draft, audio, send, began, seat_cue)

    def commit(self, draft):
        # Keep one snapshot until the matching acknowledgement. A cut before
        # that point must not teach Felix an unheard answer.
        c = self.call
        if draft.pending and c.seat.role and (draft.seat != c.seat or draft.dialogue.turns != c.dialogue.turns):
            self.unconfirmed = (c.seat, c.custom, c.dialogue, c.info, c._audio)
        self.metrics.update(draft.__dict__.pop('turn_stats', {}))
        super().commit(draft)

    async def play(self, events, send, began=None):
        generation = self.generation
        await super().play(events, send, began)
        if generation == self.generation and events and events[-1]['event']=='mark':
            self.sent_at = time.monotonic()

    def accepts_key(self, digit):
        return digit == '0' or (self.disclosed and digit in '123567*#')

    def process(self, msg):
        c = self.call
        event = msg['event']
        if event == 'mark' and c.pending and msg['mark']['name'] == c.pending:
            self.unconfirmed = None
            if self.sent_at is not None:
                self.metrics['mark_return_ms'] = round(1000*(time.monotonic()-self.sent_at))
                self.sent_at = None
            if c.seat.mark == c.pending:
                c.seat = replace(c.seat, heard=True)
            events = c.handle(msg)
            if not self.disclosed:
                # Only a completed disclosure may unlock input, never a stale mark.
                if c.info.get('lines') != [WELCOME]:
                    return c.say(WELCOME)
                self.disclosed = True
                if self.erased:
                    return c.say(ERASED)
                self.chat = bool(self.listener)
                return c.say(OPTIONS)
            if not self.erased and (not c.custom or c.custom[-1] not in (SCORE['home'], SCORE['stay'])):
                self.deadline = asyncio.get_running_loop().time() + self.idle_seconds
            return events
        if event == 'dtmf':
            key = msg['dtmf']['digit']
            if c.seat.pending_topic and key not in '56':
                c.seat = replace(c.seat, pending_topic='')
            self.deadline = None
            self.hinted = False
            if key == '0':
                self.chat = False
                self.erased = True
                c.keypad_only = True
                self.window.reset()
                self.window.floor = 100
                c.erase()
                return c.say(ERASED if self.disclosed else WELCOME)
            if key == '*':
                return c.direct('stop')
            self.erased = False
            if key == '#':
                self.chat = bool(self.listener) and not self.chat
                c.keypad_only = not self.chat
                return c.say(('Listening on. ' if self.chat else 'Listening off. ') +
                             ('Five for home. Six to stay.' if c.cue else 'One records. Two borrows.'))
            if key == '1':
                c.erase()
                return c.direct('capture')
            if key == '2' or (key == '7' and not c.cue):
                return cast(c, borrowed=True)
            if not c.cue:
                return c.say('No take yet. Press one to record three seconds or two to borrow.')
            if key == '7':
                return cast(c)
            if key in '56':
                return seat_turn(c, 'home' if key == '5' else 'stay')
            return c.perform(replay=True)
        if event == 'media' and c.state == 'recording':
            if msg.get('_missing_samples'):
                c.take_gap = True
            # Call.handle trims and measures the completed take. Rendering is
            # deferred, so replace the general studio scene before any audio plays.
            events = c.handle(msg)
            if events:
                return cast(c) if c.cue else c.say(RETRY)
            return events
        return c.handle(msg)

    async def interrupt(self, send):
        self.deadline = None
        self.hinted = False
        self.sent_at = None
        if self.unconfirmed:
            c = self.call
            c.seat, c.custom, c.dialogue, c.info, c._audio = self.unconfirmed
            self.unconfirmed = None
        if self.feeding:
            self.feeding.cancel()
        self.partial = self.feeding = None
        await super().interrupt(send)

    async def timed_input(self, source, send):
        """Keep one receive outstanding across the reminder. Never count narration."""
        it = aiter(source)
        pending = None
        loop = asyncio.get_running_loop()
        try:
            while True:
                if self.deadline is None and pending is None:
                    yield await anext(it)
                    continue
                if pending is None:
                    pending = asyncio.ensure_future(anext(it))
                delay = None if self.deadline is None else max(0, self.deadline-loop.time())
                if delay is not None and (delay == 0 or not (await asyncio.wait([pending], timeout=delay))[0]):
                    self.deadline = None
                    if self.hinted:
                        self.chat = False
                        await self.answer(None, send, ('say', GOODBYE))
                        if self.playback:
                            await self.playback
                        return
                    self.hinted = True
                    reminder = CHOICE if self.call.cue else OFFER
                    if not self.chat:
                        reminder = 'Five for home. Six to stay.' if self.call.cue else 'Press two for studio knocks.'
                    await self.answer(None, send, ('say', reminder))
                    continue
                msg = await pending
                pending = None
                yield msg
        except StopAsyncIteration:
            return
        finally:
            if pending is not None:
                pending.cancel()
                await asyncio.gather(pending, return_exceptions=True)

    async def run(self, incoming, send):
        try:
            async with aclosing(self.timed_input(incoming, send)) as messages:
                await super().run(messages, send)
        finally:
            if self.feeding:
                self.feeding.cancel()
                await asyncio.gather(self.feeding,return_exceptions=True)
            self.unconfirmed = self.partial = self.feeding = self.sent_at = None
            self.deadline = None
            self.disclosed = False
            self.window.floor = 100
