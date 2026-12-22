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


def independent_session(n):
    with connect(url+'?view=studio',origin='http://127.0.0.1:8765',proxy=None) as conn:
        def run(event, **fields):
            conn.send(json.dumps(dict(event=event,streamSid=str(n),id=n,**fields)))
            result=json.loads(conn.recv(timeout=20))
            assert result['id']==n
            assert all(m['streamSid']==str(n) for m in result['events'])
            return result
        assert not run('start',start=dict(streamSid=str(n),mediaFormat=FORMAT))['cue']
        result=run('direction',text='western' if n%2 else 'space')
        assert result['genre']==('western' if n%2 else 'space')
        result=run('dtmf',dtmf=dict(digit='2'))
        assert result['source']=='studio' and result['info']['count']==3
        assert result['genre']==('western' if n%2 else 'space')
        assert not run('stop')['cue']


from concurrent.futures import ThreadPoolExecutor
from websockets.exceptions import ConnectionClosed
with ThreadPoolExecutor(max_workers=4) as pool:
    list(pool.map(independent_session,range(8)))
for invalid in ('bad json','[]','{}','x'*8193):
    with connect(url,origin='http://127.0.0.1:8765',proxy=None) as conn:
        conn.send(invalid)
        try:
            conn.recv(timeout=5)
            raise AssertionError('Invalid input accepted')
        except ConnectionClosed as exc:
            assert exc.rcvd.code == 1008
print('8 isolated sessions and malformed socket checks passed')
