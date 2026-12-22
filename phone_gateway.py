"""Isolated inbound gateway factory. Not mounted on the studio or publicly exposed."""
import asyncio
import re
import secrets
from urllib.parse import parse_qs
from xml.etree.ElementTree import Element, SubElement, tostring

from fastapi import FastAPI, HTTPException, Request, Response, WebSocket, WebSocketDisconnect
from rehearsal_stream import RehearsalStream


def build_gateway(origin, token, sessions, *, allowed_calls=0, seconds=120):
    """One process, finite test allowance. No outbound API or account operations."""
    from twilio.request_validator import RequestValidator
    if not re.fullmatch(r'https://[A-Za-z0-9.-]+',origin) or not token:
        raise ValueError('A fixed HTTPS origin and validation token are required')
    if not 1 <= seconds <= 180 or not 0 <= allowed_calls <= 10:
        raise ValueError('Invalid rehearsal limits')
    validator = RequestValidator(token)
    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
    tickets = {}
    socket_url = 'wss://' + origin[8:] + '/media'

    @app.post('/voice')
    async def voice(request: Request):
        nonlocal allowed_calls
        raw = await request.body()
        if len(raw)>16384 or request.url.query:
            raise HTTPException(400)
        params = parse_qs(raw.decode('utf-8'),keep_blank_values=True)
        if any(len(v)!=1 for v in params.values()):
            raise HTTPException(400)
        fields = {k:v[0] for k,v in params.items()}
        sig = request.headers.get('x-twilio-signature','')
        if not sig or not validator.validate(origin+'/voice',fields,sig):
            raise HTTPException(403)
        root = Element('Response')
        call = fields.get('CallSid')
        if not call or allowed_calls<=0 or call in tickets:
            SubElement(root,'Reject')
        else:
            allowed_calls -= 1
            nonce = secrets.token_urlsafe(24)
            tickets[call] = (nonce,asyncio.get_running_loop().time()+30)
            stream = SubElement(SubElement(root,'Connect'),'Stream',url=socket_url)
            SubElement(stream,'Parameter',name='ticket',value=nonce)
        return Response(tostring(root),media_type='application/xml')

    @app.websocket('/media')
    async def media(ws: WebSocket):
        sig = ws.headers.get('x-twilio-signature','')
        if ws.url.query or not sig or not any(validator.validate(url,{},sig)
                                             for url in (socket_url,origin+'/media')):
            return await ws.close(code=1008)
        await ws.accept()

        async def incoming():
            started = False
            while True:
                msg = await asyncio.wait_for(ws.receive_json(),timeout=15 if started else 5)
                event = msg['event']
                if not started:
                    if event == 'connected':
                        continue
                    if event != 'start':
                        raise ValueError
                    data = msg['start']
                    sid = data['callSid']
                    nonce, expiry = tickets.get(sid,('',0))
                    ticket = data.get('customParameters',{}).get('ticket','')
                    if (not nonce or asyncio.get_running_loop().time()>expiry
                            or not secrets.compare_digest(nonce,ticket)):
                        raise ValueError
                    del tickets[sid]
                    started = True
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
        except (ValueError,TypeError,KeyError,TimeoutError,AttributeError):
            await ws.close(code=1008)
    return app
