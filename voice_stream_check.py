"""In-memory 8 kHz loop. Synthetic caller, real Vosk, Qwen and optional Piper."""
import asyncio
import subprocess
from time import monotonic
from pathlib import Path
import os
from foley import packets,decode
from local_ai import Writer
from neural_voice import Narrator
from rehearsal_stream import RehearsalStream
from speech import Listener
from studio import Call, FORMAT


async def check():
    call=Call(voice=Narrator(),writer=Writer())
    stream=RehearsalStream(call,Listener())
    queue=asyncio.Queue()
    sent=[]
    counter=0

    def put(event,**fields):
        nonlocal counter
        counter+=1
        queue.put_nowait(dict(event=event,sequenceNumber=str(counter),streamSid='MZlocal',**fields))

    async def incoming():
        while True:
            yield await queue.get()

    async def send(event):
        sent.append((monotonic(),event))

    async def wait(event,after=0):
        async with asyncio.timeout(35):
            while not any(x['event']==event for _,x in sent[after:]):
                if task.done():
                    await task
                    raise AssertionError('disconnected')
                await asyncio.sleep(.01)

    task=asyncio.create_task(stream.run(incoming(),send))
    put('start',start=dict(streamSid='MZlocal',mediaFormat=FORMAT))
    await wait('media')
    put('dtmf',dtmf={'digit':'#'})
    await wait('clear')
    await wait('media',len(sent))
    for text in ['How can I make the sound of rain','Make it funny']:
        audio=subprocess.check_output(['ffmpeg','-v','error','-f','lavfi','-i',
            'flite=text='+text+':voice=slt','-ar','8000','-f','s16le','-'])
        first=len(sent)
        start=monotonic()
        for payload in packets(audio+bytes(12800)):
            put('media',media=dict(track='inbound',payload=payload))
            await asyncio.sleep(.02)
        await wait('clear',first)
        cut=next(i for i in range(first,len(sent)) if sent[i][1]['event']=='clear')
        print('Interruption after',round(sent[cut][0]-start,3),'seconds including leading silence')
        await wait('media',cut)
        print('Reply',call.info)
        if text.startswith('How'):
            assert 'rain' in call.info['heard'] and call.info['conversational']
            await wait('mark',cut)
            pcm=decode(x['media']['payload'] for _,x in sent[cut:] if x['event']=='media')
            if os.getenv('CAPTURE_DIR'):
                dest=Path(os.environ['CAPTURE_DIR'])/'phone-test.mp3'
                subprocess.run(['ffmpeg','-y','-v','error','-f','s16le','-ar','8000',
                    '-i','pipe:0','-b:a','32k',str(dest)], input=audio+bytes(6400)+pcm,check=True)
            put('mark',mark=sent[-1][1]['mark'])
            put('dtmf',dtmf={'digit':'2'})
            await wait('media',len(sent))
        else:
            assert call.genre=='comedy'
    put('stop')
    await task
    assert not call.cue and not call.dialogue.turns
    print('Phone conversation passed')


if __name__=='__main__':
    asyncio.run(check())
