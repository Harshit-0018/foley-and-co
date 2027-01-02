"""Local speech to first audible Foley response. Real Vosk and synthetic 8 kHz callers."""
import argparse
import asyncio
import audioop
from math import ceil
from statistics import median
from time import perf_counter
import subprocess

from foley import packets,decode
from inbound_slots import RenderBudget
from seat_stress_check import template
from copy import deepcopy
from seat_entry import SeatStream
from speech import Listener


def fixture(words,voice):
    raw = subprocess.check_output(['ffmpeg','-v','error','-f','lavfi','-i',
        'flite=text='+words+':voice='+voice,'-ar','8000','-f','s16le','-'])
    return [decode([part]) for part in packets(raw+bytes(14400))]


async def run(turns=30, concurrent=False, *, collect=False):
    samples = [(words,voice,fixture(words,voice)) for voice in ('slt','rms')
               for words in ('go home','stay on air')]
    t = perf_counter()
    listener = Listener(seat=True)
    print('Vosk startup ms',round(1000*(perf_counter()-t)),flush=True)
    budget = RenderBudget(3)

    deadlines = 0

    async def trial(i):
        nonlocal deadlines
        words,voice,frames = samples[i%len(samples)]
        call = deepcopy(template(i%2))
        call.sid = "trial-"+str(i)
        link = SeatStream(call, listener)
        link.run_native = budget.run
        link.retry_audio = bytes(320)
        link.chat = link.disclosed = True
        out = asyncio.Queue()
        due = perf_counter()
        for frame in frames:
            await asyncio.sleep(max(0,due-perf_counter()))
            due = max(due+.02,perf_counter()+.015)
            if audioop.rms(frame,2)>max(300,link.window.floor*3):
                onset = perf_counter()
            for event,audio in link.window.push(frame):
                if event=='interrupt':
                    await link.interrupt(out.put)
                else:
                    link.job = asyncio.create_task(link.answer(audio,out.put))
            if link.job:
                break
        result = None
        async with asyncio.timeout(12):
            while True:
                item = await out.get()
                if item['event']=='mark':
                    break
                if item['event']=='media' and audioop.rms(decode([item['media']['payload']]),2)>800:
                    result = round(1000*(perf_counter()-onset))
                    break
        if result is not None:
            # Verify the actual branch by the duration of the first reply pulse.
            data = bytearray(decode([item['media']['payload']]))
            while len(data)<len(call.cue)+2880+3200:
                item = await out.get()
                assert item['event']=='media'
                data.extend(decode([item['media']['payload']]))
            tail = data[len(call.cue)+2880+1600:len(call.cue)+2880+2080]
            assert (audioop.rms(tail,2)>400)==('home' in words)
        if result is None:
            deadlines += link.metrics['timed_out']
            print('Deadline' if link.metrics['timed_out'] else 'Clarification',flush=True)
        await link.interrupt(out.put)
        call.close()
        print(i,voice,words,result,flush=True)
        return result

    await trial(0)
    width = 3 if concurrent else 1
    times = []
    for start in range(1,turns+1,width):
        indices = range(start,min(turns+1,start+width))
        batch = await asyncio.gather(*(trial(i) for i in indices))
        times.extend(t for t in batch if t is not None)
        while budget.running:
            await asyncio.sleep(.001)
    times.sort()
    print('Warm resolved',len(times),'of',turns,'under 1s',sum(x<1000 for x in times),
          'p50',median(times) if times else None,'p95',times[ceil(.95*len(times))-1] if times else None)
    if collect:
        return times, deadlines
    assert len(times)==turns and median(times)<1200 and times[ceil(.95*turns)-1]<2200


async def suite(group_size=30, *, sustained=False):
    """Repeat the Phase 44 mix with a fresh model and one cold turn per group."""
    total = 4*group_size
    times = []
    deadlines = 0
    groups = (True,)*4 if sustained else (False,True,False,False)
    for number, concurrent in enumerate(groups,1):
        print('Group',number,'streams',3 if concurrent else 1,flush=True)
        batch, timeout_count = await run(group_size,concurrent=concurrent,collect=True)
        times.extend(batch)
        deadlines += timeout_count
    times.sort()
    fast = sum(ms<1000 for ms in times)
    print('Resolved',len(times),f'/{total}, deadlines',deadlines,'under 1s',fast,
          'p50',median(times) if times else None,
          'p95',times[ceil(.95*len(times))-1] if times else None,'max',max(times,default=None))
    assert len(times)==total and not deadlines, 'Missed spoken choices'
    assert fast==total, 'One or more responses took at least a second'


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--suite',action='store_true',help='check 120 warm choices against the one-second goal')
    mode.add_argument('--extended',action='store_true',help='check 500 warm choices, including 125 concurrent turns')
    mode.add_argument('--sustained',action='store_true',help='500 turns in batches of up to three throughout')
    mode.add_argument('--concurrent', action='store_true', help='send three callers at a time')
    args = parser.parse_args()
    if args.suite or args.extended or args.sustained:
        asyncio.run(suite(30 if args.suite else 125,sustained=args.sustained))
    else:
        asyncio.run(run(concurrent=args.concurrent))
