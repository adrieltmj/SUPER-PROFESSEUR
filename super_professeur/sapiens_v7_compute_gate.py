"""Process-wide bounded blocking inference admission; never starts a model."""
import asyncio
from concurrent.futures import ThreadPoolExecutor
from threading import Lock
from .sapiens_v7_titan_host import CachedProfile, MIB


class ComputeBusy(Exception):
    pass


def compute_capacity(p):
    # Host headroom only: not a proof that model weights fit.
    if p.available_ram is None or p.available_ram < 512*MIB:
        return 0
    return 2 if p.cpus >= 4 and p.available_ram >= 4096*MIB else 1


class ComputeGate:
    def __init__(self, profiles=None):
        self.profiles = profiles if profiles is not None else CachedProfile()
        self._pool = ThreadPoolExecutor(max_workers=2, thread_name_prefix='sp-compute')
        self._lock = Lock()
        self._active = 0
        self._exclusive = False
        self._closed = False

    def snapshot(self):
        with self._lock:
            return {'active': self._active, 'exclusive': self._exclusive,
                    'capacity': compute_capacity(self.profiles()), 'closed': self._closed}

    def submit(self, fn, *args, exclusive=False):
        with self._lock:
            cap = compute_capacity(self.profiles())
            if self._closed or self._active >= cap or self._exclusive or (exclusive and self._active):
                raise ComputeBusy('Local compute capacity unavailable')
            self._active += 1
            self._exclusive = exclusive
            try:
                future = self._pool.submit(fn, *args)
            except BaseException:
                self._active -= 1
                self._exclusive = False
                raise
        # A completed future can run its callback synchronously: register outside lock.
        future.add_done_callback(self._release)
        return future

    def _release(self, future):
        with self._lock:
            self._active -= 1
            if not self._active:
                self._exclusive = False

    async def run(self, fn, *args, timeout=20, exclusive=False):
        future = self.submit(fn, *args, exclusive=exclusive)
        # Cancel the await, not the reservation: the concurrent future owns it.
        return await asyncio.wait_for(asyncio.wrap_future(future), timeout=timeout)

    def close(self):
        with self._lock:
            self._closed = True
        self._pool.shutdown(wait=False, cancel_futures=True)


LOCAL_COMPUTE = ComputeGate()
