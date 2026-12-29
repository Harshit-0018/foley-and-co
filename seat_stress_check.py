"""Three simultaneous synthetic Seat lines, interrupted on first audible output."""
import asyncio
import copy
from functools import lru_cache
import audioop
from math import ceil
from statistics import median
from time import perf_counter

from foley import decode
from inbound_slots import RenderBudget
from seat_entry import SeatStream
from soundcast import seat_turn
from studio import Call
from test_seat_audio import taps, PATTERNS
from test_studio import start


@lru_cache(maxsize=len(PATTERNS))
def template(i):
    call = Call(lambda _: bytes(320))
    start(call, 'local-'+str(i))
    call.source = 'mic'
    call.cue = taps(PATTERNS[i%len(PATTERNS)])
    seat_turn(call, 'cast steps')
    call.pending = None
    call.state = 'ready'
    return call


def line(i):
    call = copy.deepcopy(template(i%len(PATTERNS)))
    call.sid = 'local-'+str(i)
    link = SeatStream(call, None)
    link.disclosed = True
    link.retry_audio = bytes(320)
    return link


async def exercise(link, choice):
    call = link.call
    out = asyncio.Queue()
    then = perf_counter()
    link.job = asyncio.create_task(link.answer(None, out.put, ('seat',choice)))
    while True:
        item = await out.get()
        assert item['streamSid'] == call.sid and item['event'] == 'media'
        if audioop.rms(decode([item['media']['payload']]),2)>800:
            break
    cut = perf_counter()
    stale = str(call.serial)
    await link.interrupt(out.put)
    while (await out.get())['event'] != 'clear':
        pass
    cleared = perf_counter()
    link.process(dict(event='mark',streamSid=call.sid,mark=dict(name=stale)))
    assert not call.pending and not call.seat.choice and not call.seat.heard
    assert not link.metrics['timed_out'] and not link.unconfirmed
    link.process(dict(event='dtmf',dtmf=dict(digit='0')))
    assert not call.cue and not call.seat.role
    call.close()
    return (cut-then)*1000, (cleared-cut)*1000, out


async def run():
    budget = RenderBudget(3)
    times, clears = [], []
    for batch in range(34):
        links = [line(3*batch+i) for i in range(3)]
        for link in links:
            link.run_native = budget.run
        async with asyncio.timeout(8):
            rows = await asyncio.gather(*(exercise(link, ('stay','home')[(batch+i)%2])
                                          for i,link in enumerate(links)))
            while budget.running:
                await asyncio.sleep(.001)
            await asyncio.sleep(.025)
        for elapsed, clear, out in rows:
            assert out.empty()
            times.append(elapsed)
            clears.append(clear)
    for label, values in [('first audible',times),('clear',clears)]:
        p95 = sorted(values)[ceil(.95*len(values))-1]
        print('%d %s ms p50 %.1f p95 %.1f max %.1f' %
              (len(values),label,median(values),p95,max(values)))
        assert p95 < (1000 if label=='first audible' else 350)


if __name__ == '__main__':
    asyncio.run(run())
