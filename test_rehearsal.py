import asyncio
import time
import unittest

from director import directions
from foley import decode, knocks, packets
from rehearsal_stream import RehearsalStream
from studio import Call, FORMAT, WINDOW
from test_studio import start, digit
from test_director import direct


class DirectionTests(unittest.TestCase):
    def setUp(self):
        self.c = Call(lambda line: bytes(320))
        start(self.c)
        digit(self.c,'2')

    def test_protect_cue(self):
        for text in ["don't erase it", "is the sound clear?", "never delete",
                     'how do I erase this?', 'delete it?', 'do not clear the cue']:
            direct(self.c,text)
            self.assertEqual(self.c.cue,knocks(),text)
        direct(self.c,'please erase my cue')
        self.assertFalse(self.c.cue)

    def test_three_changes_one_take(self):
        direct(self.c,'make it funny with an echo and a new ending')
        d = self.c.director
        self.assertEqual((d.genre,d.effect,d.ending,d.takes),('comedy','echo',1,2))
        direct(self.c,'undo')
        self.assertEqual((d.genre,d.effect,d.ending,d.takes),('mystery','natural',0,3))

    def test_fuzzy_and_unknown(self):
        for query, genre in [('astronout','space'),('sheriffs','western'),('aliens','space'),
                             ('make it hilarious','comedy'),('another planet','space'),
                             ('how about a western?','western'),('what time is it','unknown')]:
            self.assertEqual(directions(query),[genre],query)

    def test_no_old_recording_in_history(self):
        for _ in range(12):
            direct(self.c,'change ending')
        self.assertEqual(len(self.c.history),8)
        digit(self.c,'1')
        self.assertFalse(self.c.cue or self.c.history)

    def test_ambiguity(self):
        self.assertEqual(directions('sheriff or astronaut'),['unknown'])


class PhoneTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.link = RehearsalStream(Call(lambda line: bytes(960)))
        self.q = asyncio.Queue()
        self.sent = []
        self.n = 0
        self.task = asyncio.create_task(self.link.run(self.events(),self.send))
        self.addAsyncCleanup(self.finish)
        self.post('connected')
        self.post('start',start={'streamSid':'MZlocal','mediaFormat':FORMAT})
        await self.until('media')

    async def events(self):
        while True:
            yield await self.q.get()

    async def send(self, msg):
        self.sent.append((time.monotonic(),msg))

    def post(self, event, **fields):
        self.n += 1
        self.q.put_nowait(dict(event=event,sequenceNumber=str(self.n),streamSid='MZlocal',**fields))

    async def until(self, event, after=0):
        async with asyncio.timeout(4):
            while not any(m['event']==event for _,m in self.sent[after:]):
                if self.task.done():
                    await self.task
                    self.fail('Disconnected')
                await asyncio.sleep(.005)

    async def finish(self):
        if not self.task.done():
            self.post('stop')
            await asyncio.wait_for(self.task,2)

    async def test_paced_frames(self):
        await self.until('mark')
        self.assertEqual([m['event'] for _,m in self.sent],['media']*3+['mark'])
        self.assertGreaterEqual(self.sent[2][0]-self.sent[0][0],.035)

    async def test_interrupt_and_late_ack(self):
        old = self.link.call.pending
        self.post('dtmf',dtmf={'digit':'2'})
        await self.until('clear')
        self.post('mark',mark={'name':old})
        self.post('dtmf',dtmf={'digit':'*'})
        await self.until('clear',next(i+1 for i,(_,m) in enumerate(self.sent) if m['event']=='clear'))
        size=len(self.sent)
        await asyncio.sleep(.07)
        self.assertEqual(len(self.sent),size)
        self.assertTrue(self.link.call.cue)

    async def test_phone_audio_roundtrip(self):
        self.post('dtmf',dtmf={'digit':'1'})
        for payload in packets(knocks().ljust(WINDOW,b'\0')):
            self.post('media',media={'track':'inbound','payload':payload})
        await self.until('clear')
        marker=next(i for i,(_,m) in enumerate(self.sent) if m['event']=='clear')
        await self.until('mark',marker)
        pcm=decode(m['media']['payload'] for _,m in self.sent[marker+1:] if m['event']=='media')
        self.assertTrue(any(pcm))
        self.assertEqual(self.link.call.info['count'],3)
        await self.finish()
        self.assertFalse(self.link.call.cue or self.link.call.buffer or self.link.playback)

    async def test_no_consent(self):
        self.post('media',media={'track':'inbound','payload':'not decoded'})
        self.post('dtmf',dtmf={'digit':'#'})
        await self.until('clear')
        self.assertFalse(self.link.call.buffer or self.link.call.cue)

    async def test_duplicate(self):
        self.n-=1
        self.post('dtmf',dtmf={'digit':'1'})
        with self.assertRaises(ValueError):
            await self.task
        self.assertEqual(self.link.call.state,'closed')
