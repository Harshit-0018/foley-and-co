"""Run against a running local rehearsal server."""
import json
from websockets.sync.client import connect
from websockets.exceptions import InvalidStatus
from studio import FORMAT
from foley import packets, knocks, decode

url = 'ws://127.0.0.1:8765/rehearse'
try:
    with connect(url, origin='https://untrusted.invalid', proxy=None):
        raise AssertionError('Unexpected origin accepted')
except InvalidStatus as exc:
    assert exc.response.status_code == 403

with connect(url,origin='http://127.0.0.1:8765',proxy=None) as ws:
    def send(event,**fields):
        ws.send(json.dumps(dict(event=event,streamSid='local',**fields)))
    def read():
        return json.loads(ws.recv(timeout=10))
    send('start',start=dict(streamSid='local',mediaFormat=FORMAT))
    assert read()[-1]['event']=='mark' and read()['state']=='playing'
    send('dtmf',dtmf=dict(digit='1'))
    assert read()[0]['event']=='clear' and read()['state']=='recording'
    for p in packets(knocks()+bytes(32000)):
        send('media',media=dict(payload=p))
    scene=read()
    assert read()['cue']
    audio=decode(x['media']['payload'] for x in scene[:-1])
    assert len(audio)>32000
    send('mark',mark=scene[-1]['mark'])
    assert read()['state']=='ready'
    send('dtmf',dtmf=dict(digit='0'))
    assert not read()['cue']
    send('stop')
    assert read()['state']=='closed'
    print('Local socket passed. Scene length',len(audio)/16000,'seconds')
