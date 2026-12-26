"""Isolated inbound gateway factory. Not mounted on the studio or publicly exposed."""
import asyncio
import json
import re
import secrets
from urllib.parse import parse_qs
from xml.etree.ElementTree import Element, SubElement, tostring

from fastapi import FastAPI, HTTPException, Request, Response, WebSocket, WebSocketDisconnect
from rehearsal_stream import RehearsalStream


class InboundClock:
    """Maintain 8 kHz presentation time across short missing inbound intervals."""
    def __init__(self):
        self.chunk = 0
        self.end = None

    def advance(self, media):
        payload = media['payload']
        if (media.get('track') != 'inbound' or not isinstance(payload,str)
                or not 4 <= len(payload) <= 4096 or len(payload)%4
                or not re.fullmatch(r'[A-Za-z0-9+/]+={0,2}', payload)):
            raise ValueError('Invalid inbound frame')
        for field in ('chunk','timestamp'):
            if not re.fullmatch('[0-9]{1,12}', media[field]):
                raise ValueError('Invalid media clock')
        chunk, start = int(media['chunk']), int(media['timestamp'])*8
        if chunk <= self.chunk or (self.end is not None and start < self.end-7):
            raise ValueError('Non-monotonic media')
        gap = 0 if self.end is None else max(0, start-self.end)
        self.chunk = chunk
        self.end = start + len(payload)//4*3 - payload.count('=')
        return gap


def build_gateway(origin, token, sessions, *, allowed_calls=0, seconds=120, pilot=None):
    """One process, finite test allowance. No outbound API or account operations."""
    from twilio.request_validator import RequestValidator
    if not re.fullmatch(r'https://[A-Za-z0-9.-]+',origin) or not token:
        raise ValueError('A fixed HTTPS origin and validation token are required')
    if not 1 <= seconds <= 180 or not 0 <= allowed_calls <= 10:
        raise ValueError('Invalid rehearsal limits')
    validator = RequestValidator(token)
    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
    tickets = {}
    admitted = set()
    socket_url = 'wss://' + origin[8:] + '/media'

    @app.post('/voice')
    async def voice(request: Request):
        nonlocal allowed_calls
        if request.headers.get('content-type','').split(';')[0].lower()!='application/x-www-form-urlencoded':
            raise HTTPException(415)
        raw=bytearray()
        async for chunk in request.stream():
            if len(raw)+len(chunk)>16384:
                raise HTTPException(413)
            raw.extend(chunk)
        if request.url.query:
            raise HTTPException(400)
        try:
            params = parse_qs(raw.decode('utf-8'),keep_blank_values=True,max_num_fields=128,errors='strict')
        except ValueError:
            raise HTTPException(400) from None
        if any(len(v)!=1 for v in params.values()):
            raise HTTPException(400)
        fields = {k:v[0] for k,v in params.items()}
        sig = request.headers.get('x-twilio-signature','')
        if not sig or not sig.isascii() or not validator.validate(origin+'/voice',fields,sig):
            raise HTTPException(403)
        root = Element('Response')
        call = fields.get('CallSid')
        if (not call or allowed_calls<=0 or call in admitted
                or (pilot and not pilot.reserve(fields))):
            SubElement(root,'Reject')
        else:
            admitted.add(call)
            allowed_calls -= 1
            nonce = secrets.token_urlsafe(24)
            tickets[call] = (nonce,asyncio.get_running_loop().time()+30)
            stream = SubElement(SubElement(root,'Connect'),'Stream',url=socket_url)
            SubElement(stream,'Parameter',name='ticket',value=nonce)
            SubElement(root,'Hangup')
        return Response(tostring(root),media_type='application/xml',headers={'Cache-Control':'no-store'})

    @app.websocket('/media')
    async def media(ws: WebSocket):
        sig = ws.headers.get('x-twilio-signature','')
        if ws.url.query or not sig or not sig.isascii() or not any(validator.validate(url,{},sig)
                                             for url in (socket_url,socket_url+'/',origin+'/media',origin+'/media/')):
            return await ws.close(code=1008)
        await ws.accept()

        async def incoming():
            clock = InboundClock()
            started = False
            connected = False
            while True:
                # Local speech generation can outlast an ordinary idle interval.
                thinking = adapter.job is not None and not adapter.job.done()
                idle = 35 if thinking else 15
                packet = await asyncio.wait_for(ws.receive(),timeout=idle if started else 5)
                if packet['type']=='websocket.disconnect':
                    raise WebSocketDisconnect(packet.get('code',1000))
                raw = packet.get('text')
                if not isinstance(raw,str):
                    raise ValueError('Expected JSON text')
                if len(raw)>8192:
                    raise ValueError
                msg = json.loads(raw)
                if not isinstance(msg,dict):
                    raise ValueError
                event = msg['event']
                if not started:
                    if event == 'connected':
                        if connected or msg.get('protocol')!='Call' or msg.get('version')!='1.0.0':
                            raise ValueError
                        connected=True
                        continue
                    if event != 'start':
                        raise ValueError
                    data = msg['start']
                    sid = data['callSid']
                    if pilot and (not connected or data.get('accountSid')!=pilot.account
                                  or msg.get('streamSid')!=data['streamSid']
                                  or data.get('tracks')!=['inbound']
                                  or not re.fullmatch(r'MZ[0-9a-fA-F]{32}',data['streamSid'])):
                        raise ValueError
                    nonce, expiry = tickets.get(sid,('',0))
                    ticket = data.get('customParameters',{}).get('ticket','')
                    if (not nonce or asyncio.get_running_loop().time()>expiry
                            or not secrets.compare_digest(nonce,ticket)):
                        raise ValueError
                    del tickets[sid]
                    started = True
                elif event in ('connected','start'):
                    raise ValueError
                if event=='dtmf' and msg['dtmf'].get('track') not in (None,'inbound_track','inbound'):
                    raise ValueError
                if pilot and event=='media':
                    gap = clock.advance(msg['media'])
                    # Keep the caller's timing intact. Never classify a long dropout as a pause.
                    if gap and (adapter.call.state=='recording' or adapter.chat):
                        if gap > 1600:
                            raise ValueError('Discontinuous audio')
                        msg['_missing_samples'] = gap
                    else:
                        msg.pop('_missing_samples',None)
                if pilot and event=='stop' and 'stop' in msg:
                    if msg['stop']['callSid']!=sid or msg['stop']['accountSid']!=pilot.account:
                        raise ValueError('Unexpected stop identity')
                yield msg
                if event == 'stop':
                    return

        try:
            async with asyncio.timeout(seconds):
                adapter = sessions()
                if not isinstance(adapter,RehearsalStream):
                    raise ValueError
                await adapter.run(incoming(),ws.send_json)
            await ws.close()
        except WebSocketDisconnect:
            pass
        except (ValueError,TypeError,KeyError,TimeoutError,AttributeError,OverflowError,RecursionError):
            await ws.close(code=1008)
    return app
