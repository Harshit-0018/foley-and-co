import asyncio, time
from rehearsal_stream import RehearsalStream
from studio import FORMAT, WINDOW
from foley import decode, packets, knocks

async def check():
    link=RehearsalStream()
    sent=[]
    started=time.monotonic()
    async def send(event):
        sent.append((time.monotonic(),event))
    async def wait_for(event):
        async with asyncio.timeout(25):
            while not sent or sent[-1][1]['event']!=event:
                await asyncio.sleep(.01)
    async def source():
        yield dict(event='connected')
        yield dict(event='start',sequenceNumber='1',start=dict(streamSid='local',mediaFormat=FORMAT))
        await wait_for('media')
        print('First response',round(time.monotonic()-started,3))
        yield dict(event='dtmf',streamSid='local',sequenceNumber='2',dtmf=dict(digit='1'))
        for i,p in enumerate(packets(knocks().ljust(WINDOW,b'\0')),3):
            await asyncio.sleep(.02)
            t=time.monotonic()
            yield dict(event='media',sequenceNumber=str(i),streamSid='local',media=dict(track='inbound',payload=p))
        await wait_for('mark')
        start=next(i for i,(_,m) in enumerate(sent) if m['event']=='clear')+1
        data=sent[start:-1]
        out=decode(m['media']['payload'] for _,m in data)
        print('Frames',len(data),'after final input to first frame',round(data[0][0]-t,3),'duration',len(out)/16000,'delivery time',round(data[-1][0]-data[0][0],3))
        assert link.call.info['count']==3
        yield dict(event='mark',sequenceNumber='153',streamSid='local',mark=sent[-1][1]['mark'])
        yield dict(event='stop',sequenceNumber='154',streamSid='local')
    await link.run(source(),send)
    assert not link.call.cue
asyncio.run(check())
