"""Bounded local scheduler for trusted callables, explicit opt-in, one event loop."""
import asyncio
from dataclasses import dataclass
from collections import deque
from math import isfinite


class ScheduleRefused(RuntimeError):
    pass


@dataclass
class Job:
    fn: object
    args: tuple
    deadline: float
    future: asyncio.Future
    exclusive: bool


class LocalScheduler:
    def __init__(self, gate, *, max_pending=8, high_burst=2):
        if type(max_pending) is not int or not 1 <= max_pending <= 32 or type(high_burst) is not int or not 1 <= high_burst <= 4:
            raise ValueError('Invalid scheduler bounds')
        self.gate, self.max_pending, self.high_burst = gate, max_pending, high_burst
        self.loop = asyncio.get_running_loop()
        self.high, self.normal = deque(), deque()
        self.burst = 0
        self.worker = None
        self.closed = False

    def _check_loop(self):
        if asyncio.get_running_loop() is not self.loop:
            raise ScheduleRefused('Scheduler belongs to another event loop')

    def _prune(self):
        now = self.loop.time()
        for queue in (self.high, self.normal):
            for _ in range(len(queue)):
                job = queue.popleft()
                if job.future.done():
                    continue
                if now >= job.deadline:
                    job.future.set_exception(TimeoutError('Queued job expired'))
                else:
                    queue.append(job)

    def submit(self, fn, *args, priority='normal', timeout=30, exclusive=True):
        self._check_loop()
        if self.closed:
            raise ScheduleRefused('Scheduler closed')
        if not callable(fn) or priority not in ('normal','high') or type(exclusive) is not bool or type(timeout) not in (int,float) or not isfinite(timeout) or not 0 < timeout <= 120:
            raise ValueError('Invalid scheduled operation')
        self._prune()
        if len(self.high)+len(self.normal) >= self.max_pending:
            raise ScheduleRefused('Local queue full')
        future = self.loop.create_future()
        job = Job(fn,args,self.loop.time()+timeout,future,exclusive)
        (self.high if priority=='high' else self.normal).append(job)
        if self.worker is None or self.worker.done():
            self.worker = self.loop.create_task(self._drain())
        return future

    def _next(self):
        self._prune()
        if self.high and (not self.normal or self.burst < self.high_burst):
            self.burst = min(self.high_burst,self.burst+1)
            return self.high.popleft()
        if self.normal:
            self.burst = 0
            return self.normal.popleft()
        return None

    async def _drain(self):
        while not self.closed:
            job = self._next()
            if job is None:
                return
            remaining = job.deadline-self.loop.time()
            if remaining <= 0:
                job.future.set_exception(TimeoutError('Queued job expired'))
                continue
            try:
                # Gate keeps reservation until actual completion, even after await cancellation.
                result = await self.gate.run(job.fn,*job.args,timeout=remaining,exclusive=job.exclusive)
            except asyncio.CancelledError:
                job.future.cancel()
                raise
            except Exception as exc:
                if not job.future.done():
                    job.future.set_exception(exc)
            else:
                if not job.future.done():
                    if self.loop.time() >= job.deadline:
                        job.future.set_exception(TimeoutError('Scheduled job expired'))
                    else:
                        job.future.set_result(result)

    async def close(self):
        self._check_loop()
        self.closed = True
        for queue in (self.high,self.normal):
            while queue:
                queue.popleft().future.cancel()
        if self.worker is not None:
            self.worker.cancel()
            await asyncio.gather(self.worker,return_exceptions=True)
