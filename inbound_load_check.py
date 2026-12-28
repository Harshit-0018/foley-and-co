"""Measure two rounds of three signed local streams. No carrier or API keys."""
import asyncio
import resource
import statistics
import sys
import unittest

from test_inbound_slots import RepeatTests


def run():
    samples = []

    # Run the sampler on the gateway's event loop, not on the test-driver thread.
    async def sample():
        loop = asyncio.get_running_loop()
        while True:
            due = loop.time() + .02
            await asyncio.sleep(.02)
            samples.append(max(0, loop.time()-due)*1000)

    class Measured(RepeatTests):
        def setUp(self):
            super().setUp()
            portal = self.client.portal
            sampler = portal.start_task_soon(sample)
            self.addCleanup(sampler.cancel)

    case = Measured('test_two_rounds_of_three_distinct_recordings_and_replays')
    if not unittest.TextTestRunner().run(case).wasSuccessful():
        raise SystemExit(1)
    if len(samples) < 20:
        raise RuntimeError('Too few loop samples')
    rss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    mib = rss / (1024**2 if sys.platform == 'darwin' else 1024)
    p95 = statistics.quantiles(samples, n=100)[94]
    print(f'ASGI synthetic narration, samples={len(samples)}, peak RSS={mib:.1f} MiB, '
          f'20 ms timer lag p95={p95:.1f} ms, max={max(samples):.1f} ms')


if __name__ == '__main__':
    run()
