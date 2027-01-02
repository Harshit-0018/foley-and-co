"""Run the existing speech probes alongside sustained CPU-bound audio work."""
import argparse
import audioop
import multiprocessing as mp
import os
from pathlib import Path
import subprocess
import sys
import time


def cpu_sample(cores):
    """Linux CPU ticks including steal, excluding guest ticks counted twice."""
    values = {}
    for line in Path('/proc/stat').read_text().splitlines():
        name, *ticks = line.split()
        if name.startswith('cpu') and name[3:].isdigit() and int(name[3:]) in cores:
            data = list(map(int,ticks[:8]))
            values[int(name[3:])] = (sum(data),data[7])
    return values


def steal_fraction(before, after):
    fractions = {}
    for core,(total,stolen) in before.items():
        end, lost = after[core]
        if end>total:
            fractions[core] = (lost-stolen)/(end-total)
    return fractions


def select_four():
    """Choose the fixed affinity before launching any load or measuring speech."""
    allowed = os.sched_getaffinity(0)
    start = cpu_sample(allowed)
    time.sleep(5)
    rates = steal_fraction(start,cpu_sample(allowed))
    if len(rates)<4:
        raise SystemExit('At least four measurable Linux CPUs are required.')
    selected = sorted(rates,key=lambda core:(rates[core],core))[:4]
    os.sched_setaffinity(0,selected)
    print('Preflight steal by selected CPU', {c:f'{rates[c]:.1%}' for c in selected},flush=True)


def mix(ready, begin, stop, cpu, background_nice):
    if background_nice:
        os.nice(background_nice)
    # A bounded local resampling workload. No files or caller data.
    block = bytes(range(256))*128
    ready.set()
    if not begin.wait(150):
        return
    before = time.process_time()
    deadline = time.monotonic()+1800
    while not stop.is_set() and time.monotonic()<deadline:
        converted,_ = audioop.ratecv(block,2,1,8000,16000,None)
        audioop.add(converted,audioop.mul(converted,2,.25),2)
    cpu.value = time.process_time()-before


def run(probe, background_nice=0):
    if not __debug__ or os.environ.get('PYTHONOPTIMIZE'):
        raise SystemExit('Run without Python optimization so the benchmark assertions are active.')
    workers = 3
    cores = sorted(os.sched_getaffinity(0))
    if len(cores)!=4:
        raise SystemExit('Use taskset to select four shared Linux CPUs for the load test.')
    context = mp.get_context('spawn')
    stop = context.Event()
    begin = context.Event()
    jobs = []
    print('Shared CPUs', cores, 'background audio workers',workers,
          'worker niceness increment',background_nice,flush=True)
    try:
        for _ in range(workers):
            ready = context.Event()
            cpu = context.Value('d',0)
            job = context.Process(target=mix,args=(ready,begin,stop,cpu,background_nice))
            job.start()
            jobs.append((job,cpu))
            if not ready.wait(30):
                raise RuntimeError('Audio worker failed to start')
        before = cpu_sample(cores)
        start = time.monotonic()
        begin.set()
        result = subprocess.run([sys.executable,'-u',*probe],cwd=Path(__file__).parent,
                                timeout=1700,check=False)
        elapsed = time.monotonic()-start
        after = cpu_sample(cores)
        alive = all(job.is_alive() for job,_ in jobs)
    finally:
        stop.set()
        begin.set()
        for job,_ in jobs:
            job.join(5)
            if job.is_alive():
                job.terminate()
                job.join()
    print('Steal during probe by CPU',
          {c:f'{rate:.1%}' for c,rate in steal_fraction(before,after).items()},flush=True)
    seconds = [cpu.value for _,cpu in jobs]
    utilization = sum(seconds)/(elapsed*len(cores))
    print('Probe wall seconds',round(elapsed,2),'worker CPU seconds',
          [round(s,2) for s in seconds],'background CPU share',f'{utilization:.1%}',flush=True)
    if not alive or any(job.exitcode for job,_ in jobs) or utilization<.50:
        raise RuntimeError('Background work did not sustain at least half the available CPU capacity')
    result.check_returncode()


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--sustained',action='store_true',help='500 paced turns with concurrent callers throughout')
    mode.add_argument('--extended', action='store_true', help='run 500 paced turns')
    mode.add_argument('--accuracy',action='store_true')
    parser.add_argument('--strict',action='store_true',help='enforce Phase 53 accuracy and correction targets')
    parser.add_argument('--background-nice',type=int,choices=range(20),default=0,
                        help='lower the priority of background jobs by this amount on Linux')
    parser.add_argument('--select-four',action='store_true',
                        help='choose four fixed CPUs by preflight Linux steal time')
    args = parser.parse_args()
    if args.strict and not args.accuracy:
        parser.error('--strict requires --accuracy')
    if args.select_four:
        select_four()
    if args.accuracy:
        probe = ['seat_speech_matrix.py','--workers','2']
        if args.strict:
            probe.append('--strict')
    else:
        mode = '--sustained' if args.sustained else '--extended' if args.extended else '--suite'
        probe = ['seat_speech_timing.py',mode]
    run(probe,args.background_nice)
