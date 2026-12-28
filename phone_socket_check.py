"""Exercise Uvicorn and a real loopback WebSocket with synthetic signed traffic."""
import asyncio
import ssl
import subprocess
import sys
import socket
import tempfile
from pathlib import Path
from xml.etree.ElementTree import fromstring

import httpx
import uvicorn
from websockets.asyncio.client import connect
from websockets.exceptions import ConnectionClosedOK
from inbound_slots import InboundLine
from phone_app import Pilot
from phone_gateway import build_gateway
from pilot_check import account, fields, origin, sid, signed, token, connect as send_start
from rehearsal_stream import RehearsalStream
from studio import Call, WINDOW
from phone_app import load_sessions
from seat_entry import WELCOME, SCORE
from foley import decode, packets, knocks
import json


class Fixture:
    """Serialize the same start frames used by the ASGI check."""
    def __init__(self):
        self.frames=[]

    def send_json(self,msg):
        self.frames.append(json.dumps(msg))


async def check(tls=False,real=False,repeat=False,seat=False):
    with tempfile.TemporaryDirectory() as folder, socket.socket() as sock:
        sock.bind(('127.0.0.1',0))
        port=sock.getsockname()[1]
        policy=Pilot(origin,account,fields['From'],fields['To'],Path(folder)/'slot')
        config = {}
        trust = None
        http, socket_scheme = 'http','ws'
        if tls:
            pem,key = Path(folder)/'test.pem',Path(folder)/'test.key'
            subprocess.run(['openssl','req','-x509','-newkey','rsa:2048','-nodes','-days','1',
                            '-subj','/CN=localhost','-addext','subjectAltName=IP:127.0.0.1',
                            '-keyout',str(key),'-out',str(pem)],check=True,capture_output=True)
            config = dict(ssl_keyfile=str(key),ssl_certfile=str(pem))
            trust = ssl.create_default_context(cafile=str(pem))
            http,socket_scheme = 'https','wss'
        build = load_sessions(seat=seat) if real else None
        sessions=[]
        def session():
            link = build() if real else RehearsalStream(Call(lambda _:b'\x01\x10'*320))
            sessions.append(link)
            return link
        if repeat:
            app=build_gateway(origin,token,session,line=InboundLine(account,fields['To']),seconds=180)
        else:
            app=build_gateway(origin,token,session,allowed_calls=1,pilot=policy)
        server=uvicorn.Server(uvicorn.Config(app,log_level='error',access_log=False,ws_max_size=8192,**config))
        runner=asyncio.create_task(server.serve(sockets=[sock]))
        try:
            async with asyncio.timeout(90 if real else 10):
                while not server.started:
                    if runner.done():
                        raise RuntimeError('Loopback failed to start')
                    await asyncio.sleep(.02)
                async with httpx.AsyncClient(trust_env=False,verify=trust or True) as client:
                    response=await client.post(f'{http}://127.0.0.1:{port}/voice',data=fields,
                                               headers=signed(origin+'/voice',fields))
                    response.raise_for_status()
                    ticket=fromstring(response.content).find('.//Parameter').attrib['value']
                fixture=Fixture()
                send_start(fixture,ticket)
                async with connect(f'{socket_scheme}://127.0.0.1:{port}/media',proxy=None,ssl=trust,
                                   additional_headers=signed(origin+'/media',{})) as ws:
                    for frame in fixture.frames:
                        await ws.send(frame)
                    seq,chunk = 1,0
                    async def push(event,**extra):
                        nonlocal seq
                        seq+=1
                        await ws.send(json.dumps(dict(event=event,streamSid=sid,sequenceNumber=str(seq),**extra)))
                    async def key(digit):
                        await push('dtmf',dtmf=dict(track='inbound_track',digit=digit))
                    async def audio(data):
                        nonlocal chunk
                        for payload in packets(data):
                            chunk+=1
                            await push('media',media=dict(track='inbound',chunk=str(chunk),
                                timestamp=str((chunk-1)*20),payload=payload))
                            await asyncio.sleep(.02)
                    async def until(event):
                        frames=[]
                        async with asyncio.timeout(32):
                            while True:
                                msg=json.loads(await ws.recv())
                                assert msg['streamSid']==sid
                                if msg['event']=='media':
                                    frames.append(msg['media']['payload'])
                                if msg['event']==event:
                                    return msg,frames
                    if seat:
                        welcome, frames = await until('mark')
                        adapter = sessions[-1]
                        assert not adapter.chat and adapter.call.info['lines']==[WELCOME]
                        print('Disclosure length', len(frames)*.02, 'seconds', flush=True)
                        await push('mark', mark=welcome['mark'])
                        options, more = await until('mark')
                        print('Complete prompt length', (len(frames)+len(more))*.02, 'seconds', flush=True)
                        assert adapter.chat
                        await push('mark', mark=options['mark'])
                        await key('1')
                        await audio(knocks().ljust(WINDOW,b'\0'))
                        await until('media')
                        assert adapter.chat and adapter.call.source == 'mic'
                        assert adapter.call.custom[0] == SCORE['opening']
                        spoken = subprocess.check_output(['ffmpeg','-v','error','-f','lavfi','-i',
                            'flite=text=Go home:voice=slt','-ar','8000','-f','s16le','-'])
                        await audio(spoken+bytes(12800))
                        await until('clear')
                        mark, frames = await until('mark')
                        assert adapter.call.custom[-1] == SCORE['home'] and any(decode(frames))
                        print('Recorded take, automatic casting and spoken home passed', flush=True)
                    elif real:
                        await until('media')
                        await key('1')
                        await until('clear')
                        cue=knocks()
                        await audio((cue[:9600]+bytes(8000)+cue[9600:]).ljust(WINDOW,b'\0'))
                        await until('media')
                        adapter=sessions[-1]
                        assert adapter.call.rhythm=='held'
                        await key('#')
                        await until('clear')
                        await until('media')
                        pitch=subprocess.check_output(['ffmpeg','-v','error','-f','lavfi','-i',
                              'flite=text=Improvise a submarine rescue:voice=slt','-ar','8000','-f','s16le','-'])
                        await audio(pitch+bytes(12800))
                        # Real calls keep sending inbound frames while Felix talks.
                        async def silence():
                            while True:
                                await audio(bytes(320))
                        inbound=asyncio.create_task(silence())
                        try:
                            await until('clear')
                            mark,frames=await until('mark')
                        finally:
                            inbound.cancel()
                            await asyncio.gather(inbound,return_exceptions=True)
                        assert any(decode(frames)) and adapter.call.custom
                        assert 'submarine' in adapter.call.custom[0] and 'hatch' in adapter.call.custom[1]
                        print('TLS scene source',adapter.call.info['source'],'frames',len(frames),flush=True)
                    else:
                        mark,frames=await until('mark')
                        assert len(frames)==2 and any(decode(frames))
                    await push('mark',mark=mark['mark'])
                    await key('0')
                    if seat:
                        await until('mark')
                        assert not adapter.chat and not adapter.call.cue and not adapter.call.custom
                    await push('stop',stop=dict(accountSid=account,callSid=fields['CallSid']))
                    try:
                        await ws.recv()
                    except ConnectionClosedOK:
                        assert ws.close_code==1000
                    else:
                        raise AssertionError('Expected audio stream to end')
        finally:
            server.should_exit=True
            await runner
        adapter=sessions[-1]
        assert adapter.call.state=='closed' and not adapter.call.cue and not adapter.call.pitches
        assert not adapter.chat and adapter.metrics['marks']==(3 if seat else 1)
        print('TLS' if tls else 'HTTP',adapter.metrics)
    print('Loopback POST, upgrade, signed stream, audio, mark and hangup passed')


if __name__=='__main__':
    seat = '--seat' in sys.argv
    real = seat or '--models' in sys.argv
    asyncio.run(check(real or '--tls' in sys.argv, real, seat or '--repeat' in sys.argv, seat))
