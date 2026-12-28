"""Single-worker admission for repeat inbound calls. Never stores caller numbers."""
import asyncio
import re
import secrets
import time
from collections import OrderedDict
from dataclasses import dataclass


@dataclass(frozen=True)
class InboundLine:
    account: str
    destination: str

    def __post_init__(self):
        if not re.fullmatch(r'AC[0-9a-fA-F]{32}', self.account):
            raise ValueError('Invalid account SID')
        if not re.fullmatch(r'\+[1-9][0-9]{6,14}', self.destination):
            raise ValueError('Invalid inbound number')


class Slots:
    """Reserve, claim and release are synchronous on the same ASGI event loop.

    Count pending upgrades against capacity. Expire them lazily before every
    admission or claim. Keep a bounded retry history separate from live slots.
    """
    def __init__(self, line, *, capacity=3, clock=time.monotonic):
        self.line = line
        self.capacity = capacity
        self.clock = clock
        self.draining = False
        self.pending = {}
        self.active = set()
        self.recent = OrderedDict()

    def expire(self):
        now = self.clock()
        for sid, (_, deadline) in list(self.pending.items()):
            if deadline <= now:
                del self.pending[sid]
        while self.recent and next(iter(self.recent.values())) <= now:
            self.recent.popitem(last=False)
        return now

    def reserve(self, fields):
        now = self.expire()
        sid = fields.get('CallSid', '')
        if (self.draining or fields.get('AccountSid') != self.line.account
                or fields.get('To') != self.line.destination
                or fields.get('Direction') != 'inbound'
                or not re.fullmatch(r'CA[0-9a-fA-F]{32}', sid)
                or sid in self.recent or sid in self.active or sid in self.pending
                or len(self.pending) + len(self.active) >= self.capacity):
            return None
        nonce = secrets.token_urlsafe(24)
        self.pending[sid] = (nonce, now + 30)
        self.recent[sid] = now + 300
        if len(self.recent) > 4096:
            self.recent.popitem(last=False)
        return nonce

    def claim(self, sid, ticket):
        self.expire()
        entry = self.pending.get(sid)
        if not entry or not secrets.compare_digest(entry[0], ticket):
            raise ValueError('Invalid stream ticket')
        del self.pending[sid]
        self.active.add(sid)

    def drain(self):
        """Stop new reservations, honoring tickets already sent to callers."""
        self.draining = True

    def idle(self):
        self.expire()
        return not self.pending and not self.active

    def release(self, sid):
        self.active.discard(sid)


class RenderBudget:
    """Count native work until completion even after its caller has hung up."""
    def __init__(self, limit):
        self.limit = limit
        self.running = set()

    def finished(self, future):
        self.running.discard(future)
        if not future.cancelled():
            future.exception()  # Also retrieve errors after a caller abandons a turn.

    async def run(self, action, *args):
        if len(self.running) >= self.limit:
            raise RuntimeError('Render capacity reached')
        future = asyncio.get_running_loop().run_in_executor(None, action, *args)
        self.running.add(future)
        future.add_done_callback(self.finished)
        return await asyncio.shield(future)
