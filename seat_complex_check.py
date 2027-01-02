"""Paced local 8 kHz speech through the last outbound frame and loopback mark."""
import argparse
import asyncio
import audioop
from copy import deepcopy
from time import perf_counter

from foley import decode
from inbound_slots import RenderBudget
from local_ai import Writer
from neural_voice import Narrator
from seat_audio import prepare_answers
from seat_entry import SeatStream
from seat_speech_timing import fixture
from seat_stress_check import template
from speech import Listener

CASES = (
    ('stay actually go home', 'home', ''),
    ('go home actually stay', 'stay', ''),
    ('go home because family matters', 'home', 'family'),
    ('stay on air because people are listening', 'stay', 'listeners'),
)


async def trial(listener, narrator, writer, budget, frames, expected, detail):
    call = deepcopy(template(0))
    call.engine, call.writer = narrator, writer
    call._audio.clear()
    link = SeatStream(call, listener)
    link.run_native = budget.run
    link.chat = link.disclosed = True
    link.retry_audio = narrator('Please repeat that.')
    out = asyncio.Queue()
    due = perf_counter()
    last = first = spoken = None
    offset = 0
    try:
        for frame in frames:
            await asyncio.sleep(max(0,due-perf_counter()))
            due = max(due+.02,perf_counter()+.015)
            if audioop.rms(frame,2)>max(300,link.window.floor*3):
                last = perf_counter()
            for event,audio in link.window.push(frame):
                if event == 'interrupt':
                    await link.interrupt(out.put)
                elif event == 'utterance':
                    link.job = asyncio.create_task(link.answer(audio,out.put))
            if link.job:
                break
        if not link.job or last is None:
            return 'no endpoint', None, None, None
        async with asyncio.timeout(55):
            while True:
                item = await out.get()
                elapsed = round(1000*(perf_counter()-last))
                if item['event'] == 'mark':
                    link.process(item)
                    break
                if item['event'] != 'media':
                    continue
                pcm = decode([item['media']['payload']])
                if first is None and audioop.rms(pcm,2)>800:
                    first = elapsed
                # In the mixed version count speech only in the silent gap
                # before Nell's first hit. No bell or click can trigger it.
                voice = pcm[max(0,len(call.cue)-offset):max(0,len(call.cue)+2880-offset)]
                if voice and spoken is None and audioop.rms(voice,2)>300:
                    spoken = elapsed
                offset += len(pcm)
        if call.seat.choice and call.seat.choice != expected:
            return 'wrong', None, None, elapsed
        if not call.seat.heard or first is None or spoken is None:
            return 'timeout' if link.metrics['timed_out'] else 'unresolved', None, None, elapsed
        if detail and detail not in call.seat.first_image:
            return 'missing detail', first, spoken, elapsed
        return 'correct', first, spoken, elapsed
    finally:
        await link.interrupt(out.put)
        call.close()


async def main(strict=False):
    models = Listener(seat=True), Narrator(), Writer(), RenderBudget(3)
    prepare_answers(models[1])
    results = []
    for voice in ('slt','rms'):
        for words, expected, detail in CASES:
            row = await trial(*models, fixture(words,voice), expected, detail)
            print(voice, words, 'status, Foley ms, narration ms, mark ms', *row, flush=True)
            results.append(row)
    print('Fully grounded',sum(row[0]=='correct' for row in results),'of',len(results))
    if any(row[0] != 'correct' for row in results):
        raise SystemExit('Review unresolved or incorrect complex directions')
    taps = sum(row[1]<850 for row in results)
    labels = sum(row[2]<2000 for row in results)
    print('Foley under 850 ms',taps,'narration under 2 s',labels)
    if strict and (taps != len(results) or labels != len(results)):
        raise SystemExit('Complex speech exceeded a latency target')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--strict',action='store_true',help='require every tap under 850 ms and voice under 2 s')
    asyncio.run(main(parser.parse_args().strict))
