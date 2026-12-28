import math
import struct
import unittest
from contextlib import ExitStack
from unittest.mock import Mock
from fastapi.testclient import TestClient
from pilot_check import account, post, connect, signed, origin, token, sid
from phone_app import rehearsal_app
from rehearsal_stream import RehearsalStream
from soundcast import SCORE, ROLES, seat_turn, suggest
from studio import Call
from test_studio import start, digit
from phone_voice import respond


class Casting(unittest.TestCase):
    def test_six_textures(self):
        def tone(hz, ms):
            return b''.join(struct.pack('<h',int(10000*math.sin(i*hz*math.pi/4000))) for i in range(ms*8))
        tap=tone(120,80)
        for name,data in zip(ROLES,[tap,tone(800,500),tone(2000,600),tone(130,600),
                                    tap+bytes(2400)+tap,tone(2000,220)]):
            self.assertEqual(suggest(data),name)
        self.assertIsNone(suggest(bytes(320)))

    def test_all_routes_and_erasure(self):
        c=Call(lambda _:bytes(320))
        start(c)
        digit(c,'2')
        original=c.cue
        listener=Mock()
        for role in ROLES:
            listener.transcribe.return_value='cast '+role
            respond(c,listener,bytes(640))
            self.assertTrue(c.custom[-1].startswith(SCORE['ask']))
            for end in ('home','stay'):
                seat_turn(c,end)
                expected=c.custom
                self.assertEqual(expected[-1],SCORE[end])
                self.assertEqual(c.cue,original)
                digit(c,'0')
                self.assertFalse(c.cue or c.custom)
                seat_turn(c,'seat '+role+' '+end)
                self.assertEqual(c.custom,expected)
        self.assertIsNone(seat_turn(c,'seat invalid stay'))

    def test_asides_follow_current_take_and_do_not_change_it(self):
        call = Call(lambda _: bytes(320))
        start(call)
        digit(call,'2')
        for role in ROLES:
            for ending in ('', 'home', 'stay'):
                seat_turn(call, ('seat '+role+' '+ending).strip())
                cut = call.custom
                for question, expected in [('what did you hear', ROLES[role][1]),
                                           ('why', SCORE['feelings'][ending or 'ask']),
                                           ('make me laugh', SCORE['asides'][role][1])]:
                    seat_turn(call, question)
                    self.assertIn(expected, call.info['lines'][0])
                    self.assertIs(call.custom, cut)
                self.assertIsNone(seat_turn(call, 'do not make me laugh'))
        digit(call, '0')
        self.assertIsNone(seat_turn(call, 'what did you hear'))

    def test_keypad_recovery_after_unclear_speech(self):
        stream=RehearsalStream(Call(lambda _:bytes(320)),Mock(),voice_first=True)
        start(stream.call)
        for key,expected in [('7','ask'),('5','home'),('6','stay')]:
            stream.process(dict(event='dtmf',dtmf=dict(digit=key)))
            self.assertTrue(stream.call.custom[-1].startswith(SCORE[expected]))
        self.assertEqual(stream.call.source,'studio')

    def test_three_signed_streams_and_repeat(self):
        links=[]
        def session():
            link=RehearsalStream(Call(lambda _:bytes(320)),Mock(),voice_first=True)
            links.append(link)
            return link
        app=rehearsal_app(session)
        with TestClient(app) as client:
            def join(stack,i):
                call='CA'+str(i)*32
                ticket=post(client,CallSid=call).find('.//Parameter').get('value')
                ws=stack.enter_context(client.websocket_connect('/media',headers=signed(origin+'/media',{})))
                connect(ws,ticket,callSid=call,accountSid=account)
                self.assertEqual(ws.receive_json()['event'],'media')
                return ws
            with ExitStack() as stack:
                streams=[join(stack,i) for i in (1,2,3)]
                self.assertTrue(all(x.chat for x in links))
                streams[0].send_json(dict(event='dtmf',sequenceNumber='2',streamSid=sid,dtmf=dict(digit='0')))
                while streams[0].receive_json()['event']!='clear':
                    pass
                self.assertTrue(links[1].chat and links[2].chat)
                for ws in streams:
                    ws.send_json(dict(event='stop',sequenceNumber='3',streamSid=sid))
            with ExitStack() as stack:
                ws=join(stack,4)
                self.assertTrue(links[-1].chat)
                self.assertFalse(links[-1].call.cue)
                self.assertIsNotNone(post(client,CallSid='CA'+'5'*32).find('Reject'))
                ws.send_json(dict(event='stop',sequenceNumber='2',streamSid=sid))
