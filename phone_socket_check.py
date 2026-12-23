"""Exercise Uvicorn and a real loopback WebSocket with synthetic signed traffic."""
import asyncio
import socket
import tempfile
from pathlib import Path
from xml.etree.ElementTree import fromstring

import httpx
import uvicorn
from websockets.asyncio.client import connect
from websockets.exceptions import ConnectionClosedOK
from phone_app import Pilot
from phone_gateway import build_gateway
from pilot_check import account, fields, origin, sid, signed, token, connect as send_start
from rehearsal_stream import RehearsalStream
from studio import Call
from foley import decode
import json


class Fixture:
    """Serialize the same start frames used by the ASGI check."""
    def __init__(self):
        self.frames=[]

    def send_json(self,msg):
        self.frames.append(json.dumps(msg))


async def check():
    with tempfile.TemporaryDirectory() as folder, socket.socket() as sock:
        sock.bind(('127.0.0.1',0))
        port=sock.getsockname()[1]
        policy=Pilot(origin,account,fields['From'],fields['To'],Path(folder)/'slot')
        def session():
            return RehearsalStream(Call(lambda _:b'\x01\x10'*320))
        app=build_gateway(origin,token,session,allowed_calls=1,pilot=policy)
        server=uvicorn.Server(uvicorn.Config(app,log_level='error',access_log=False,ws_max_size=8192))
        runner=asyncio.create_task(server.serve(sockets=[sock]))
        try:
            async with asyncio.timeout(10):
                while not server.started:
                    if runner.done():
                        raise RuntimeError('Loopback failed to start')
                    await asyncio.sleep(.02)
                async with httpx.AsyncClient(trust_env=False) as client:
                    response=await client.post(f'http://127.0.0.1:{port}/voice',data=fields,
                                               headers=signed(origin+'/voice',fields))
                    response.raise_for_status()
                    ticket=fromstring(response.content).find('.//Parameter').attrib['value']
                fixture=Fixture()
                send_start(fixture,ticket)
                async with connect(f'ws://127.0.0.1:{port}/media',proxy=None,
                                   additional_headers=signed(origin+'/media',{})) as ws:
                    for frame in fixture.frames:
                        await ws.send(frame)
                    frames=[]
                    while True:
                        msg=json.loads(await ws.recv())
                        assert msg['streamSid']==sid
                        if msg['event']=='mark':
                            break
                        frames.append(msg['media']['payload'])
                    assert len(frames)==2 and any(decode(frames))
                    await ws.send(json.dumps(dict(event='mark',streamSid=sid,
                                                  sequenceNumber='2',mark=msg['mark'])))
                    await ws.send(json.dumps(dict(event='stop',streamSid=sid,sequenceNumber='3')))
                    try:
                        await ws.recv()
                    except ConnectionClosedOK:
                        assert ws.close_code==1000
                    else:
                        raise AssertionError('Expected audio stream to end')
        finally:
            server.should_exit=True
            await runner
    print('Loopback POST, upgrade, signed stream, audio, mark and hangup passed')


if __name__=='__main__':
    asyncio.run(check())
