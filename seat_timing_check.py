"""Local Seat output latency and interruption probe. No provider or microphone."""
import asyncio
import audioop
from math import ceil
from time import perf_counter

from foley import decode
from seat_entry import SeatStream
from soundcast import seat_turn
from studio import Call
from test_seat_audio import taps, PATTERNS
from test_studio import start


async def run():
    call = Call(lambda _: bytes(320))
    start(call)
    stream = SeatStream(call,None)
    stream.disclosed = True
    call.source = 'mic'
    sent = asyncio.Queue()
    timings = []
    for i in range(31):
        call.cue = taps(PATTERNS[i%2])
        seat_turn(call,'cast steps')
        call.pending = None
        call.state = 'ready'
        start_time = perf_counter()
        call.defer_render = True
        try:
            action, = stream.process(dict(event='dtmf',dtmf=dict(digit='5' if i%2 else '6')))
        finally:
            call.defer_render = False
        stream.job = asyncio.create_task(stream.answer(None,sent.put,action))
        async with asyncio.timeout(3):
            while True:
                msg = await sent.get()
                assert msg['event']=='media'
                if audioop.rms(decode([msg['media']['payload']]),2)>800:
                    timings.append((perf_counter()-start_time)*1000)
                    break
        await stream.interrupt(sent.put)
        assert (await sent.get())['event']=='clear'
        assert sent.empty() and not call.seat.heard
    call.close()
    warm = sorted(timings[1:])
    print('Local keypad to first audible frame, synthetic input and narration, ms')
    print('first %.1f, warm p50 %.1f, p95 %.1f, below 1 s %d/30, clears %d/31' %
          (timings[0],warm[14],warm[ceil(.95*len(warm))-1],sum(t<1000 for t in warm),stream.metrics['clears']))
    assert warm[28] < 1000 and stream.metrics['clears']==31


if __name__=='__main__':
    asyncio.run(run())
