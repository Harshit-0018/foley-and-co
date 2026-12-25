"""Offline, individually paced phone frames. No HTTP route or dialing capability."""
import asyncio
import time
import copy
from phone_voice import SpeechWindow, respond
from foley import decode

from studio import Call, WINDOW
from foley import FRAME, RATE

PROMPT = 'Felix here! Press one. Knock three times or rustle paper for rain. You have three seconds. Delay the last knock to change the ending. Two plays mine. Five turns them into a gavel. Pound toggles voice chat.'
GUIDE = 'Voice chat on. Say add sparks, use original sound, or make it a courtroom. Press zero to erase and stop listening.'
KEYS = 'Press one. Knock three times or rustle paper for rain. You have three seconds. Delay the last knock to change the ending. Two plays mine. Five turns them into a gavel. Star stops. Zero erases.'


class RehearsalStream:
    """Consume an ordered input stream and emit media, mark and clear individually."""
    def __init__(self, call=None, listener=None):
        self.listener = listener
        self.chat = False
        self.window = SpeechWindow()
        self.job = None
        self.call = call or Call()
        self.call.rhythm_endings = True
        self.call.welcome = PROMPT if listener else KEYS
        self.playback = None
        self.sequence = 0

    async def abandon(self):
        if self.job:
            self.job.cancel()
            try:
                await self.job
            except asyncio.CancelledError:
                pass
            self.job = None

    async def interrupt(self, send):
        await self.abandon()
        await self.cancel()
        if self.call.pending:
            await send(self.call.send('clear'))
        self.call.pending = None
        self.call.buffer = b''
        self.call.state = 'ready'

    async def answer(self, audio, send):
        # Cancelled CPU jobs can finish privately but cannot revive an old turn.
        draft = copy.copy(self.call)
        for key in ('director','dialogue','history','layers','_audio','info'):
            setattr(draft,key,copy.deepcopy(getattr(self.call,key)))
        if getattr(draft.voice, "__self__", None) is self.call:
            draft.voice = draft.narrate
        try:
            events = await asyncio.to_thread(respond,draft,self.listener,audio)
        except (ValueError, RuntimeError, OSError):
            # A failed turn must not replace a good cue or mutate the next session.
            events = await asyncio.to_thread(draft.say, 'I lost that line. Please try again.')
            self.call.pending, self.call.serial, self.call.state = draft.pending, draft.serial, draft.state
            self.playback = asyncio.create_task(self.play(events,send))
            return
        self.call.__dict__.update(draft.__dict__)
        if getattr(self.call.voice, "__self__", None) is draft:
            self.call.voice = self.call.narrate
        self.playback = asyncio.create_task(self.play(events,send))

    async def cancel(self):
        if self.playback:
            self.playback.cancel()
            try:
                await self.playback
            except asyncio.CancelledError:
                pass
            self.playback = None

    async def play(self, events, send):
        due = time.monotonic()
        for item in events:
            if item['event'] == 'media':
                await asyncio.sleep(max(0, due-time.monotonic()))
                due = max(due + FRAME / RATE, time.monotonic() + .010)
            await send(item)

    def process(self, msg):
        if msg['event'] == 'dtmf' and msg['dtmf']['digit'] == '#':
            self.chat = bool(self.listener) and not self.chat
            return self.call.say(GUIDE if self.chat else KEYS)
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
                    if digit not in tuple('0123456789*#'):
                        continue
                    await self.interrupt(send)
                    self.window.reset()
                    if digit=='0':
                        self.chat = False
                if event == 'stop':
                    break
                if event == 'media':
                    if c.state != 'recording':
                        if self.chat:
                            media = msg['media']
                            if media.get('track') != 'inbound' or len(media['payload'])>4096:
                                raise ValueError('Invalid voice frame')
                            for kind, audio in self.window.push(decode([media['payload']])):
                                if kind == 'interrupt':
                                    await self.interrupt(send)
                                else:
                                    self.job = asyncio.create_task(self.answer(audio,send))
                        continue
                    if msg['media'].get('track') != 'inbound':
                        raise ValueError('Expected caller track')
                if event == 'start' or event == 'dtmf' or (
                        event == 'media' and len(c.buffer) >= WINDOW - 6144):
                    events = await asyncio.to_thread(self.process, msg)
                else:
                    events = self.process(msg)
                if events:
                    await self.cancel()
                    self.playback = asyncio.create_task(self.play(events, send))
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
