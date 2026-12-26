"""Signed local TwiML and full duplex ASGI test. No credentials or network needed."""
import os
import sys
import subprocess
from unittest.mock import patch
from tempfile import TemporaryDirectory
from pathlib import Path
from xml.etree.ElementTree import fromstring
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect
from twilio.request_validator import RequestValidator
from phone_app import create_app,load_sessions
from studio import Call,FORMAT,WINDOW
from rehearsal_stream import RehearsalStream
from foley import packets,knocks,decode

origin='https://radio.invalid'
token='invented-local-fixture'
signer=RequestValidator(token)
account='AC'+'1'*32
call='CA'+'2'*32
sid='MZ'+'3'*32
fields=dict(AccountSid=account,CallSid=call,Direction='inbound',From='+12025550111',To='+12025550112')


def signed(url,params):
    return {'X-Twilio-Signature':signer.compute_signature(url,params)}


def post(client,**changes):
    data={**fields,**changes}
    response=client.post('/voice',data=data,headers=signed(origin+'/voice',data))
    assert response.status_code==200
    return fromstring(response.content)


def connect(ws,ticket,**overrides):
    ws.send_json(dict(event='connected',protocol='Call',version='1.0.0'))
    start=dict(streamSid=sid,callSid=call,accountSid=account,mediaFormat=FORMAT,
               tracks=['inbound'],customParameters=dict(ticket=ticket))
    start.update(overrides)
    ws.send_json(dict(event='start',streamSid=sid,sequenceNumber='1',start=start))


def run(real=False):
    sessions=[]
    build=load_sessions() if real else lambda:RehearsalStream(Call(lambda _:bytes(640)))

    def factory():
        sessions.append(build())
        return sessions[-1]

    with TemporaryDirectory() as folder:
        marker=Path(folder)/'consumed'
        cfg=dict(FOLEY_PHONE_MODE='one-inbound-test',FOLEY_PUBLIC_ORIGIN=origin,
                 TWILIO_AUTH_TOKEN=token,TWILIO_ACCOUNT_SID=account,FOLEY_SLOT_FILE=str(marker),
                 FOLEY_ALLOWED_CALLER=fields['From'],FOLEY_PHONE_NUMBER=fields['To'])
        with patch.dict(os.environ,{'FOLEY_PHONE_MODE':''}):
            with TestClient(create_app()) as disabled:
                assert disabled.post('/voice').status_code==404
        with patch.dict(os.environ,cfg),patch('phone_app.load_sessions',return_value=factory):
            with TestClient(create_app()) as client:
                for changes in [dict(From='+12025550113'),dict(To=fields['From']),
                                dict(Direction='outbound-api'),dict(AccountSid='AC'+'4'*32)]:
                    assert post(client,**changes).find('Reject') is not None
                assert not marker.exists()
                root=post(client)
                assert marker.exists() and marker.stat().st_size==0
                assert root.find('Hangup') is not None
                stream=root.find('Connect/Stream')
                assert stream.attrib['url']=='wss://radio.invalid/media'
                ticket=stream.find('Parameter').attrib['value']
                auth=signed('wss://radio.invalid/media/',{})
                for bad in [dict(accountSid='AC'+'5'*32),dict(callSid='CA'+'4'*32),
                            dict(tracks=['outbound']),dict(streamSid='MZ'+'6'*32)]:
                    try:
                        with client.websocket_connect('/media',headers=auth) as ws:
                            connect(ws,ticket,**bad)
                            ws.receive_json()
                            raise AssertionError('Unexpected audio')
                    except WebSocketDisconnect as e:
                        assert e.code==1008
                with client.websocket_connect('/media',headers=auth) as ws:
                    connect(ws,ticket)
                    n=1

                    def push(event,**kwargs):
                        nonlocal n
                        n+=1
                        ws.send_json(dict(event=event,sequenceNumber=str(n),streamSid=sid,**kwargs))

                    def key(digit):
                        push('dtmf',dtmf=dict(track='inbound_track',digit=digit))

                    packet_count = 0
                    def send_audio(pcm):
                        nonlocal packet_count
                        for payload in packets(pcm):
                            packet_count+=1
                            push('media',media=dict(track='inbound',payload=payload,
                                                  timestamp=str((packet_count-1)*20),chunk=str(packet_count)))

                    def until(event):
                        frames=[]
                        for _ in range(1800):
                            msg=ws.receive_json()
                            assert msg['streamSid']==sid
                            if msg['event']==event:
                                return msg,frames
                            if msg['event']=='media':
                                frames.append(msg['media']['payload'])
                        raise AssertionError(event)

                    until('media')
                    key('1')
                    until('clear')
                    # Move only the last knock later in the signed stream.
                    regular = knocks()
                    delayed = regular[:9600] + bytes(8000) + regular[9600:]
                    send_audio(delayed.ljust(WINDOW,b'\0'))
                    mark,frames=until('mark')
                    assert sessions[-1].call.info['count']==3 and any(decode(frames))
                    push('mark',mark=mark['mark'])
                    active = sessions[-1].call
                    assert active.rhythm == 'held' and active.director.ending == 1
                    if not real:
                        first = decode(frames)
                        key('5')
                        second_mark, frames = until('mark')
                        assert active.genre == 'comedy' and active.director.ending == 1
                        assert 'gavel' in active.info['lines'][1]
                        # Silent fixture narrator isolates the rendered caller track.
                        assert decode(frames) == first
                        push('mark',mark=second_mark['mark'])
                    if real:
                        key('#')
                        until('media')
                        audio=subprocess.check_output(['ffmpeg','-v','error','-f','lavfi','-i',
                            'flite=text=How can I make the sound of rain:voice=slt','-ar','8000','-f','s16le','-'])
                        send_audio(audio+bytes(12800))
                        until('clear')
                        until('media')
                        assert sessions[-1].call.info.get('conversational')
                    key('0')
                    push('stop',stop=dict(accountSid=account,callSid=call))
                    while ws.receive()['type']!='websocket.close':
                        pass
                assert not sessions[-1].call.cue and sessions[-1].call.state=='closed'
                assert post(client,CallSid='CA'+'9'*32).find('Reject') is not None
            try:
                create_app()
            except RuntimeError:
                pass
            else:
                raise AssertionError('Consumed pilot reopened')
    print('Pilot passed including startup gate, signatures, identity, audio, erase and restart',
          'with local AI' if real else 'with fixture voice')


if __name__=='__main__':
    run('--models' in sys.argv)
