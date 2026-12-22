import unittest
import audioop
from foley import knocks, packets, decode, bursts
from studio import Call, FORMAT, WINDOW, trim, render

def start(call, sid='local'):
    return call.handle(dict(event='start', start=dict(streamSid=sid, mediaFormat=FORMAT)))

def digit(call, key):
    return call.handle(dict(event='dtmf', streamSid=call.sid, dtmf=dict(digit=key)))

def feed(call, pcm):
    result = []
    for p in packets(pcm):
        result.extend(call.handle(dict(event='media', streamSid=call.sid, media=dict(payload=p))))
    return result

def ack(call, token):
    call.handle(dict(event='mark', streamSid=call.sid, mark=dict(name=token)))

class Sessions(unittest.TestCase):
    def setUp(self):
        self.c = Call(lambda line: bytes(320))
        start(self.c)

    def test_no_consent(self):
        self.assertFalse(feed(self.c, knocks()))
        self.assertFalse(self.c.cue or self.c.buffer)

    def test_fallback(self):
        self.assertEqual(digit(self.c,'2')[0]['event'], 'clear')
        self.assertEqual(self.c.cue, knocks())

    def test_quiet_retry(self):
        digit(self.c,'1')
        self.assertEqual(feed(self.c, bytes(WINDOW))[-1]['event'],'mark')
        self.assertFalse(self.c.cue)

    def test_steady(self):
        self.assertFalse(trim(b'\x10\x10' * 24000))

    def test_timing(self):
        digit(self.c,'1')
        out = feed(self.c, knocks().ljust(WINDOW,b'\0'))
        pcm = decode(m['media']['payload'] for m in out if m['event']=='media')
        starts = bursts(pcm, threshold=1700)
        self.assertEqual(len(starts),3)
        self.assertAlmostEqual(starts[-1]-starts[0],.6)

    def test_late_ack(self):
        token = self.c.pending
        digit(self.c,'2')
        ack(self.c,token)
        self.assertEqual(self.c.state,'playing')
        ack(self.c,self.c.pending)
        self.assertEqual(self.c.state,'ready')

    def test_interrupt(self):
        digit(self.c,'2')
        self.assertEqual(digit(self.c,'0'),[{'event':'clear','streamSid':'local'}])
        self.assertFalse(self.c.cue or self.c.pending)

    def test_replay(self):
        first = digit(self.c,'2')
        second = digit(self.c,'3')
        self.assertEqual(first[1:-1],second[1:-1])

    def test_genres(self):
        digit(self.c,'2')
        for k,g in zip('456',['mystery','comedy','fantasy']):
            digit(self.c,k)
            self.assertEqual(self.c.genre,g)
            self.assertEqual(self.c.cue,knocks())

    def test_stop_mid_capture(self):
        digit(self.c,'1')
        feed(self.c,knocks())
        self.c.handle(dict(event='stop',streamSid='local'))
        self.assertFalse(self.c.buffer or self.c.sid or self.c.cue)

    def test_invalid_media(self):
        digit(self.c,'1')
        for p in ['??','A'*4100]:
            with self.assertRaises(ValueError):
                self.c.handle(dict(event='media',streamSid='local',media=dict(payload=p)))

    def test_cross_call(self):
        with self.assertRaises(ValueError):
            self.c.handle(dict(event='stop',streamSid='other'))

    def test_wrong_format(self):
        with self.assertRaises(ValueError):
            Call().handle(dict(event='start',start=dict(mediaFormat={})))

    def test_varied_cues(self):
        for volume in (.1,.25,.5,1):
            for delay in range(0,2000,40):
                raw = bytes(16*delay)+audioop.mul(knocks(),2,volume)
                clip = trim(decode(packets(raw.ljust(WINDOW,b'\0'))))
                self.assertEqual(len(bursts(clip)),3)

    def test_real_local_synthesis(self):
        scenes = [render(g,knocks()) for g in ('mystery','comedy','fantasy')]
        self.assertEqual(len(set(scenes)),3)
        for scene in scenes:
            self.assertGreater(audioop.rms(scene[:32000],2),100)
