"""Bounded blocking inference admission and aggregate local measurements."""
import asyncio
from concurrent.futures import ThreadPoolExecutor
from threading import Lock
import time
from .sapiens_v7_titan_host import CachedProfile, MIB
from .sapiens_v7_autotune import AdaptiveAdmission


class ComputeBusy(Exception):
    pass


def compute_capacity(p):
    if p.available_ram is None or p.available_ram < 512*MIB:
        return 0
    return 2 if p.cpus >= 4 and p.available_ram >= 4096*MIB else 1


class ComputeGate:
    def __init__(self, profiles=None, tuner=None):
        self.profiles = profiles if profiles is not None else CachedProfile()
        self._tuner = tuner
        self._pool = ThreadPoolExecutor(max_workers=2, thread_name_prefix='sp-compute')
        self._lock = Lock()
        self._active = 0
        self._exclusive = False
        self._closed = False
        self._stats = dict.fromkeys(('accepted', 'refused', 'submit_failed', 'completed',
            'failed', 'cancelled_before_start', 'await_deadline', 'await_cancelled',
            'reservation_wall_ns', 'worker_thread_cpu_ns', 'peak_active'), 0)

    def snapshot(self):
        with self._lock:
            return {'active': self._active, 'exclusive': self._exclusive,
                    'capacity': self._capacity(), 'closed': self._closed}

    def _capacity(self):
        base = compute_capacity(self.profiles())
        return base if self._tuner is None else self._tuner.capacity(base)

    def tuning(self):
        with self._lock:
            return None if self._tuner is None else self._tuner.snapshot()

    def metrics(self):
        """In-process aggregate only; no prompts, identities or individual history."""
        with self._lock:
            return {**self._stats, 'active': self._active,
                    'scope': 'this_gate_process_lifetime', 'energy_measured': False,
                    'child_cpu_measured': False, 'gpu_time_measured': False}

    def _work(self, fn, args):
        start = time.thread_time_ns()
        try:
            return fn(*args)
        finally:
            elapsed = max(0, time.thread_time_ns()-start)
            with self._lock:
                self._stats['worker_thread_cpu_ns'] += elapsed

    def submit(self, fn, *args, exclusive=False):
        with self._lock:
            base = compute_capacity(self.profiles())
            ticket = None if self._tuner is None else self._tuner.begin(base)
            cap = base if self._tuner is None else self._tuner.capacity(base)
            if self._closed or self._active >= cap or self._exclusive or (exclusive and self._active):
                self._stats['refused'] += 1
                raise ComputeBusy('Local compute capacity unavailable')
            self._active += 1
            self._exclusive = exclusive
            start = time.monotonic_ns()
            try:
                future = self._pool.submit(self._work, fn, args)
            except BaseException:
                self._active -= 1
                self._exclusive = False
                self._stats['submit_failed'] += 1
                if self._tuner is not None:
                    self._tuner.pressure()
                raise
            self._stats['accepted'] += 1
            self._stats['peak_active'] = max(self._stats['peak_active'], self._active)
        future.add_done_callback(lambda f: self._release(f, start, ticket, base))
        return future

    def _release(self, future, start, ticket, base):
        with self._lock:
            key = ('cancelled_before_start' if future.cancelled() else
                   'failed' if future.exception() is not None else 'completed')
            self._stats[key] += 1
            if self._tuner is not None:
                if key == 'failed':
                    self._tuner.pressure()
                elif key == 'completed' and base >= 2:
                    self._tuner.success(ticket)
            self._stats['reservation_wall_ns'] += max(0, time.monotonic_ns()-start)
            self._active -= 1
            if not self._active:
                self._exclusive = False

    async def run(self, fn, *args, timeout=20, exclusive=False):
        future = self.submit(fn, *args, exclusive=exclusive)
        wrapped = asyncio.wrap_future(future)
        try:
            done, _ = await asyncio.wait({wrapped}, timeout=timeout)
        except asyncio.CancelledError:
            with self._lock:
                self._stats['await_cancelled'] += 1
            if not wrapped.cancel() and not wrapped.cancelled():
                wrapped.exception()
            raise
        if not done:
            with self._lock:
                self._stats['await_deadline'] += 1
                if self._tuner is not None:
                    self._tuner.pressure()
            if not wrapped.cancel() and not wrapped.cancelled():
                wrapped.exception()
            raise TimeoutError('Local compute await deadline exceeded')
        return wrapped.result()

    def close(self):
        with self._lock:
            self._closed = True
        self._pool.shutdown(wait=False, cancel_futures=True)


LOCAL_COMPUTE = ComputeGate(tuner=AdaptiveAdmission())
