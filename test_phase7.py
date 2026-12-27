import asyncio
import audioop
import threading
import unittest
from unittest.mock import patch, Mock
from test_studio import start, digit, feed
from sound import measure, trim, layer_mix
from phone_voice import SpeechWindow
from rehearsal_stream import RehearsalStream
from studio import Call, WINDOW

FRAME = b'\x00\x20\x00\xe0'*80


class Mixing(unittest.TestCase):
    def setUp(self):
        self.c = Call(lambda line: bytes(320))
        start(self.c)
        digit(self.c,'2')

    def layer(self,target,remove=False):
        self.c.handle(dict(event='layer',target=target,streamSid=self.c.sid,remove=remove))

    def test_long_cue(self):
        for n in (125,150):
            cue = trim((FRAME*n).ljust(WINDOW,b'\0'))
            self.assertGreaterEqual(len(cue),320*n)
            self.assertEqual(measure(cue)['shape'],'sustained')

    def test_dc(self):
        for frame in (bytes(320),b'\x00\x10'*160):
            self.assertFalse(trim(frame*150))

    def test_timing(self):
        for n in (2,3,5):
            self.assertEqual(measure((FRAME+bytes(320*9))*n)['count'],n)
        for a,b,label in [(10,10,'quick'),(10,25,'pause'),(26,26,'slow')]:
            facts = measure((FRAME+bytes(320*(a-1)))+(FRAME+bytes(320*(b-1)))+audioop.mul(FRAME,2,2))
            self.assertEqual(facts['timing'],label)
            self.assertTrue(facts['accent'])

    def test_layers(self):
        lead = self.c.cue
        for target in ('bed','accent'):
            self.layer(target)
            feed(self.c,FRAME*150)
        self.assertEqual(set(self.c.layers),{'bed','accent'})
        old = self.c.layers.copy()
        self.layer('bed')
        feed(self.c,bytes(WINDOW))
        self.assertEqual(old,self.c.layers)
        self.layer('accent',True)
        self.assertEqual(list(self.c.layers),['bed'])
        self.assertEqual(lead,self.c.cue)
        self.c.close()
        self.assertFalse(self.c.layers or self.c._audio or self.c.cue)

    def test_duck_and_accent(self):
        bed = layer_mix(bytes(WINDOW),{'bed':FRAME},1,1)
        self.assertLess(audioop.rms(bed[16000:32000],2),audioop.rms(bed[:16000],2))
        hit = layer_mix(bytes(WINDOW),{'accent':FRAME},1,1)
        self.assertFalse(any(hit[:32000]+hit[32320:]))
        self.assertTrue(any(hit[32000:32320]))

    def test_story(self):
        self.c.writer = Mock()
        lines = ('The piano rang.', 'A key jumped.', 'It opened the door.')
        self.c.writer.story.return_value = lines
        self.c.improvise('a key',True)
        self.assertEqual(self.c.info['lines'],lines)
        self.c.writer.story.side_effect = RuntimeError()
        self.c.improvise('a bell',True)
        self.assertTrue(self.c.info['fallback'])
        self.assertEqual(self.c.custom,lines)
        self.c.direct('undo')
        self.assertIsNone(self.c.custom)

    def test_short_pause_keeps_the_same_turn(self):
        window = SpeechWindow()
        self.assertEqual([k for k,_ in window.push(FRAME*3)], ["interrupt"])
        self.assertFalse(list(window.push(bytes(320*20)+FRAME*3+bytes(320*20))))
        self.assertEqual([k for k,_ in window.push(bytes(320))], ["utterance"])

    def test_speech_window(self):
        w = SpeechWindow()
        self.assertFalse(list(w.push(FRAME*2)))
        self.assertEqual([e for e,_ in w.push(FRAME+bytes(320*25))],['interrupt','utterance'])
        self.assertEqual([e for e,_ in w.push(FRAME*550)],['interrupt','utterance'])


class Isolation(unittest.IsolatedAsyncioTestCase):
    async def test_cancelled_generation(self):
        c = Call(lambda _: bytes(320))
        start(c)
        stream = RehearsalStream(c)
        ready,release = threading.Event(),threading.Event()
        def slow(draft,*args):
            draft.voice('private reply')
            draft.layers['bed'] = FRAME
            ready.set()
            release.wait(3)
            return []
        with patch('rehearsal_stream.respond',slow):
            stream.job = asyncio.create_task(stream.answer(b'',None))
            try:
                self.assertTrue(await asyncio.to_thread(ready.wait,2))
                await stream.abandon()
                self.assertFalse(c.layers or 'private reply' in c._audio or stream.playback)
            finally:
                release.set()


class Prose(unittest.TestCase):
    def test_reject_instructions(self):
        from local_ai import story_line
        self.assertIsNone(story_line('The opening introduced the prop.'))
        self.assertEqual(story_line('the bells rang twice,.'),'The bells rang twice.')

    def test_recover_heading(self):
        from local_ai import Writer
        import json
        writer = Writer.__new__(Writer)
        writer.lock = threading.Lock()
        writer.model = Mock()
        beats = ('A key turned slowly.', 'Someone knocked three times.', 'The piano bowed politely.')
        data = dict(opening='The Midnight Piano',response=' '.join(beats[:2]),ending=beats[-1])
        choice = dict(finish_reason='stop',message=dict(content=json.dumps(data)))
        writer.model.create_chat_completion.side_effect = [
            dict(choices=[dict(finish_reason='stop',message=dict(content='{'))]),
            dict(choices=[choice])]
        self.assertEqual(writer.story('mystery',data['opening'],'three beats','a key'),beats)
