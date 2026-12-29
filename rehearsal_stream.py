"""Offline, individually paced phone frames. No HTTP route or dialing capability."""
import asyncio
import time
import copy
from phone_voice import SpeechWindow, respond
from soundcast import seat_turn, suggest, SCORE as SEAT
from phone_play import Broadcast, route
from foley import decode, packets

from studio import Call, WINDOW
from foley import FRAME, RATE

INTRO = 'Felix here, your radio director. I am listening. Say cast my sound or press seven for studio knocks. Press one to record. Zero erases.'
PROMPT = 'Felix here! Press one to record three knocks, or two to borrow mine. Press pound to speak. Zero erases your take.'
GUIDE = 'I am listening. Say cast my sound, play the last broadcast, or press four to start it. Five and six choose. Seven rewinds. Say improvise for a new scene. Pound ends voice mode.'
KEYS = 'Press one. Knock three times or rustle paper for rain. You have three seconds. Delay the last knock to change the ending. Two plays mine. Five turns them into a gavel. Star stops. Zero erases.'


class RehearsalStream:
    """Consume an ordered input stream and emit media, mark and clear individually."""
    def __init__(self, call=None, listener=None, *, voice_first=False):
        self.run_native = asyncio.to_thread
        self.voice_turn = None
        self.listener = listener
        self.chat = bool(voice_first and listener)
        self.window = SpeechWindow()
        self.job = None
        self.call = call or Call()
        self.call.rhythm_endings = True
        self.call.welcome = INTRO if self.chat else PROMPT if listener else KEYS
        self.playback = None
        self.sequence = 0
        # Local counters only. Never retain caller identities, audio or transcripts.
        self.metrics = dict(turns=0, clears=0, marks=0, stale_marks=0,
                            cancelled=0, timed_out=0, frames=0, missing_samples=0, last_first_frame_ms=None)
        self.generation = 0
        self.first_output_timeout = None
        self.turn_timeout = 24
        self.retry_audio = None

    async def abandon(self):
        if self.job:
            self.job.cancel()
            try:
                await self.job
            except asyncio.CancelledError:
                pass
            self.job = None

    async def interrupt(self, send):
        self.generation += 1
        pending = self.call.pending
        self.call.pending = None
        busy = self.job is not None and not self.job.done()
        if busy:
            self.metrics['cancelled'] += 1
        await self.abandon()
        await self.cancel()
        if pending or busy:
            self.metrics['clears'] += 1
            await send(self.call.send('clear'))
        self.call.pending = None
        self.call.buffer = b''
        self.call.state = 'ready'

    async def render_voice(self, draft, audio, send, began, seat_cue=None):
        # Only the event loop owns playback. Late worker callbacks can resolve
        # their private future but cannot send frames after a cut or hangup.
        loop = asyncio.get_running_loop()
        ready = loop.create_future()
        generation = self.generation
        def publish(pcm):
            if generation == self.generation and not ready.done():
                ready.set_result(pcm)
        def announce(pcm):
            if not loop.is_closed():
                loop.call_soon_threadsafe(publish, pcm)
        draft.on_opening = announce
        args = ((seat_turn, draft, seat_cue) if seat_cue is not None else
                (self.voice_turn or respond, draft, self.listener, audio))
        job = asyncio.create_task(self.run_native(*args))
        try:
            wait = self.first_output_timeout if self.retry_audio else None
            if wait is not None:
                wait = max(0, wait - (time.monotonic()-began))
            done, _ = await asyncio.wait((job,ready),timeout=wait,return_when=asyncio.FIRST_COMPLETED)
            if not done:
                raise TimeoutError
            if job in done:
                return job.result(), began
            pcm = ready.result()
            size = len(pcm)//(FRAME*2)*(FRAME*2)
            prefix = [draft.send('media',media={'payload':p}) for p in packets(pcm[:size])]
            if not prefix:
                return await job, began
            self.playback = asyncio.create_task(self.play(prefix,send,began))
            events = await job
            if events[:len(prefix)] != prefix:
                raise ValueError('Opening changed during render')
            await self.playback
            await asyncio.sleep(FRAME/RATE)
            return events[len(prefix):], None
        finally:
            ready.cancel()
            if not job.done():
                job.cancel()
            # No callback is retained in a committed session.
            if job.done() and not job.cancelled():
                draft.on_opening = None

    async def answer(self, audio, send, render=None):
        generation = self.generation
        began = time.monotonic()
        # Cancelled CPU jobs can finish privately but cannot revive an old turn.
        draft = copy.copy(self.call)
        for key in ('director','dialogue','history','layers','_audio','info','pitches'):
            setattr(draft,key,copy.deepcopy(getattr(self.call,key)))
        if getattr(draft.voice, "__self__", None) is self.call:
            draft.voice = draft.narrate
        self.metrics['turns'] += 1
        try:
            async with asyncio.timeout(self.turn_timeout):
                if render is None or render[0] == 'seat':
                    events, began = await self.render_voice(draft,audio,send,began,
                                                            render[1] if render else None)
                else:
                    method, arg = render
                    action = draft.say if method == 'say' else draft.perform
                    events = await self.run_native(action, arg)
        except (ValueError, RuntimeError, OSError, TimeoutError, TypeError, IndexError, KeyError) as error:
            if generation != self.generation:
                return
            if self.playback:
                await self.cancel()
                await send(self.call.send('clear'))
                self.metrics['clears'] += 1
            if isinstance(error, TimeoutError):
                self.metrics['timed_out'] += 1
            # A timed-out native worker may still own its draft. Never touch it again.
            # Reuse a pre-rendered, fixed recovery line rather than waiting on the same model.
            if self.retry_audio:
                events = self.call.play(self.retry_audio)
                self.playback = asyncio.create_task(self.play(events,send,began))
            else:
                self.call.state = 'ready'
            return
        if self.generation != generation:
            return
        self.commit(draft)
        if getattr(self.call.voice, "__self__", None) is draft:
            self.call.voice = self.call.narrate
        self.playback = asyncio.create_task(self.play(events,send,began))

    def commit(self, draft):
        self.call.__dict__.update(draft.__dict__)

    async def cancel(self):
        if self.playback:
            self.playback.cancel()
            try:
                await self.playback
            except asyncio.CancelledError:
                pass
            self.playback = None

    async def play(self, events, send, began=None):
        generation = self.generation
        due = time.monotonic()
        for item in events:
            if item['event'] == 'media':
                await asyncio.sleep(max(0, due-time.monotonic()))
            if self.generation != generation:
                return
            await send(item)
            if item['event']=='media':
                # Pace from the completed write, even after transport backpressure.
                due = max(due + FRAME / RATE, time.monotonic() + .015)
                self.metrics['frames'] += 1
                if began is not None:
                    self.metrics['last_first_frame_ms'] = round((time.monotonic()-began)*1000)
                    began = None

    def accepts_key(self, digit):
        return True

    def process(self, msg):
        if msg['event'] == 'dtmf' and msg['dtmf']['digit'] == '#':
            self.chat = bool(self.listener) and not self.chat
            return self.call.say(GUIDE if self.chat else KEYS)
        if self.chat and msg['event']=='dtmf':
            digit = msg['dtmf']['digit']
            if not isinstance(self.call.custom,Broadcast):
                if digit=='7':
                    key = suggest(self.call.cue) or 'steps'
                    return seat_turn(self.call,'cast '+key)
                if (digit in ('5','6') and isinstance(self.call.custom,tuple)
                        and self.call.custom[0]==SEAT['opening']):
                    return seat_turn(self.call,'home' if digit=='5' else 'stay')
            if digit=='4':
                return route(self.call,'play the last broadcast')
            if isinstance(self.call.custom,Broadcast) and digit in ('5','6','7'):
                return route(self.call,{'5':'first one','6':'second one','7':'rewind'}[digit])
        return self.call.handle(msg)

    async def run(self, incoming, send):
        try:
            async for msg in incoming:
                event = msg['event']
                if event not in ('connected','start','media','dtmf','mark','stop'):
                    raise ValueError('Unsupported phone event')
                if event != 'connected':
                    number = int(msg['sequenceNumber'])
                    if number <= self.sequence:
                        raise ValueError('Duplicate or reordered frame')
                    self.sequence = number
                c = self.call
                if event not in ('connected','start') and (not c.sid or msg.get('streamSid') != c.sid):
                    raise ValueError('Wrong stream')
                if event == 'start' and c.state != 'new':
                    raise ValueError('Unexpected start')
                if event == 'dtmf':
                    digit = msg['dtmf']['digit']
                    if digit not in tuple('0123456789*#') or not self.accepts_key(digit):
                        continue
                    await self.interrupt(send)
                    self.window.reset()
                    if digit=='0':
                        self.chat = False
                if event == 'stop':
                    break
                if event == 'media':
                    gap = msg.get('_missing_samples',0)
                    if not isinstance(gap,int) or not 0 <= gap <= 1600:
                        raise ValueError('Invalid media gap')
                    self.metrics['missing_samples'] += gap
                    if c.state != 'recording':
                        if self.chat:
                            media = msg['media']
                            if media.get('track') != 'inbound' or len(media['payload'])>4096:
                                raise ValueError('Invalid voice frame')
                            for kind, audio in self.window.push(bytes(2*gap)+decode([media['payload']])):
                                if kind == 'interrupt':
                                    await self.interrupt(send)
                                else:
                                    self.metrics['endpoint_ms'] = self.window.endpoint_ms
                                    self.job = asyncio.create_task(self.answer(audio,send))
                        continue
                    if gap:
                        c.buffer += bytes(min(2*gap,WINDOW-len(c.buffer)))
                    if msg['media'].get('track') != 'inbound':
                        raise ValueError('Expected caller track')
                if event == 'mark':
                    name = msg['mark']['name']
                    if not isinstance(name,str) or not name:
                        raise ValueError('Invalid mark')
                    key = 'marks' if name == c.pending else 'stale_marks'
                    self.metrics[key] += 1
                # Consume the input synchronously. Only speech and mixing may run late.
                c.defer_render = True
                try:
                    events = self.process(msg)
                finally:
                    c.defer_render = False
                if events:
                    await self.cancel()
                    for item in events:
                        if isinstance(item, tuple):
                            self.job = asyncio.create_task(self.answer(None,send,item))
                        else:
                            await send(item)
        finally:
            self.window.reset()
            self.chat = False
            try:
                await self.abandon()
            finally:
                try:
                    await self.cancel()
                finally:
                    self.call.close()
