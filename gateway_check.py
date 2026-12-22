"""No calls. Local ASGI with an invented signature secret and synthetic stream."""
from xml.etree.ElementTree import fromstring
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect
from twilio.request_validator import RequestValidator

from phone_gateway import build_gateway
from rehearsal_stream import RehearsalStream
from studio import FORMAT, Call

origin='https://studio.invalid'
token='offline-test-fixture'
signer=RequestValidator(token)
fields={'CallSid':'CAfixture'}
signature='X-Twilio-Signature'
headers={signature:signer.compute_signature(origin+'/voice',fields)}
ws_headers={signature:signer.compute_signature('wss://studio.invalid/media',{})}


def factory():
    return RehearsalStream(Call(lambda _:bytes(640)))


def start(ws, ticket):
    ws.send_json(dict(event='start',sequenceNumber='1',start=dict(
        callSid=fields['CallSid'],streamSid='MZfixture',mediaFormat=FORMAT,
        customParameters={'ticket':ticket})))


def reject(client, auth, ticket='bad'):
    try:
        with client.websocket_connect('/media',headers=auth) as ws:
            start(ws,ticket)
            ws.receive_json()
            raise AssertionError('Unexpected audio')
    except WebSocketDisconnect as exc:
        assert exc.code==1008


with TestClient(build_gateway(origin,token,factory)) as client:
    assert b'Reject' in client.post('/voice',data=fields,headers=headers).content

with TestClient(build_gateway(origin,token,factory,allowed_calls=1)) as client:
    assert client.post('/voice',data=fields).status_code==403
    assert client.post('/voice',data={'CallSid':'other'},headers=headers).status_code==403
    xml=fromstring(client.post('/voice',data=fields,headers=headers).content)
    ticket=xml.find('.//Parameter').attrib['value']
    reject(client,{})
    reject(client,ws_headers)
    with client.websocket_connect('/media',headers=ws_headers) as ws:
        start(ws,ticket)
        assert ws.receive_json()['event']=='media'
        ws.send_json(dict(event='stop',sequenceNumber='2',streamSid='MZfixture'))
    reject(client,ws_headers,ticket)
    assert b'Reject' in client.post('/voice',data=fields,headers=headers).content
print('Gateway passed: default rejection, bad signatures, wrong ticket, audio, reuse and cap')
