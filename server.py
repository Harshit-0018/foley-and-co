"""Loopback only. Never expose this rehearsal endpoint through a tunnel."""
import asyncio
import json
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse
from studio import Call
from foley import packets, knocks, RATE

app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)

@app.get('/')
def home():
    return FileResponse('studio.html', headers={'Cache-Control':'no-store'})

@app.get('/sample')
def sample():
    return list(packets(knocks()+bytes(4*RATE)))

@app.websocket('/rehearse')
async def rehearse(ws: WebSocket):
    if ws.headers.get('origin') not in ('http://127.0.0.1:8765','http://localhost:8765'):
        return await ws.close(code=1008)
    await ws.accept()
    call = Call()
    try:
        while call.state != 'closed':
            text = await asyncio.wait_for(ws.receive_text(), 90)
            if len(text) > 8192:
                raise ValueError
            msg = json.loads(text)
            before = call.state
            events = await asyncio.to_thread(call.handle, msg)
            if events:
                await ws.send_json(events)
            if before != call.state or events or msg['event'] == 'dtmf':
                await ws.send_json(dict(state=call.state, genre=call.genre, cue=bool(call.cue)))
        await ws.close()
    except WebSocketDisconnect:
        pass
    except (ValueError, TypeError, KeyError, AttributeError, TimeoutError):
        await ws.close(code=1008)
    finally:
        call.close()
