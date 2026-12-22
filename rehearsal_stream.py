"""Offline, individually paced phone frames. No HTTP route or dialing capability."""
import asyncio
import time

from studio import Call, WINDOW
from foley import FRAME, RATE

PROMPT = ('Felix here. Press two for studio knocks. '
          'Press one to sample three seconds of your sound now. '
          'Press the star key to stop, or pound for help.')
GUIDE = ('One records three seconds. Two borrows my knocks. Three replays. '
         'Four through eight change genres. Nine swaps endings. Zero erases the take.')


class RehearsalStream:
    """Consume an ordered input stream and emit media, mark and clear individually."""
    def __init__(self, call=None):
        self.call = call or Call()
        self.call.welcome = PROMPT
        self.playback = None
        self.sequence = 0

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
            return self.call.say(GUIDE)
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
                    await self.cancel()
                    if c.pending:
                        await send(c.send('clear'))
                    c.pending = None
                    c.buffer = b''
                if event == 'stop':
                    break
                if event == 'media':
                    if c.state != 'recording':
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
            await self.cancel()
            self.call.close()
