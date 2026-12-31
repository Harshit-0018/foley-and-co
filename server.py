"""Loopback only. Never expose this rehearsal endpoint through a tunnel."""
import asyncio
import json
import logging
from local_ai import Writer, PATH
import subprocess
from pathlib import Path

from fastapi import HTTPException, FastAPI, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse
from studio import Call, speak, warm_studio
from neural_voice import Narrator, PATH as VOICE
from speech import Listener, MODEL

app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
writer = None
if PATH.is_file():
    try:
        writer = Writer()
    except (ImportError, ValueError, RuntimeError, OSError):
        logging.warning('Local AI unavailable. Check requirements-ai.txt and model checksum.')
listener = None
if MODEL.is_dir():
    try:
        listener = Listener()
    except (ImportError, OSError, RuntimeError, ValueError):
        logging.warning('Local speech unavailable.')
narrator = speak
if VOICE.is_file():
    try:
        narrator = warm_studio(Narrator())
    except (ImportError, OSError, RuntimeError, ValueError):
        logging.warning('Piper unavailable. Using Flite.')
ROOT = Path(__file__).parent
ORIGINS = ('http://127.0.0.1:8765', 'http://localhost:8765')


@app.middleware('http')
async def local_only(request, next_handler):
    response = await next_handler(request)
    response.headers['Cache-Control'] = 'no-store'
    response.headers['Content-Security-Policy'] = (
        "default-src 'self'; connect-src 'self' ws://127.0.0.1:8765 ws://localhost:8765; "
        "frame-ancestors 'none'; object-src 'none'; base-uri 'none'; form-action 'none'")
    return response


@app.get('/')
def home():
    return FileResponse(ROOT / 'studio.html')


@app.get('/studio.css')
def styles():
    return FileResponse(ROOT / 'studio.css', media_type='text/css')


@app.get('/client.js')
def script():
    return FileResponse(ROOT / 'client.js', media_type='text/javascript')


@app.websocket('/rehearse')
async def rehearse(ws: WebSocket):
    if ws.headers.get('origin') not in ORIGINS:
        return await ws.close(code=1008)
    await ws.accept()
    call = Call(voice=narrator,writer=writer)
    grouped = ws.query_params.get('view') == 'studio'
    try:
        while call.state != 'closed':
            text = await asyncio.wait_for(ws.receive_text(), 90)
            if len(text) > (513000 if grouped else 8192):
                raise ValueError
            msg = json.loads(text)
            if grouped and msg['event'] == 'speech':
                transcript = await asyncio.to_thread(listener.transcribe, msg['payload']) if listener else ''
                msg = dict(event='chat',text=transcript,id=msg.get('id'),streamSid=msg['streamSid'])
            elif len(text)>8192:
                raise ValueError
            before = call.state
            # No subprocess or synthesis on individual intermediate frames.
            if msg['event'] == 'media' and len(call.buffer) < 41000:
                events = call.handle(msg)
            else:
                events = await asyncio.to_thread(call.handle, msg)
            if before == call.state and not events and msg['event'] not in ('dtmf', 'direction'):
                continue
            if grouped:
                await ws.send_json(dict(id=msg.get('id'), events=events, speech=listener is not None, **call.snapshot()))
            else:
                if events:
                    await ws.send_json(events)
                await ws.send_json(call.snapshot())
        await ws.close()
    except WebSocketDisconnect:
        pass
    except (ValueError, TypeError, KeyError, AttributeError, TimeoutError, RecursionError):
        await ws.close(code=1008)
    except (OSError, subprocess.SubprocessError):
        await ws.close(code=1011, reason='Check local FFmpeg and Flite')
    finally:
        call.close()


@app.get('/type/{name}')
def studio_asset(name: str):
    if name not in {'fraunces.woff2', 'dm-sans.woff2', 'caveat.woff2', 'grain.png'}:
        raise HTTPException(404)
    return FileResponse(ROOT / 'demo' / name)
