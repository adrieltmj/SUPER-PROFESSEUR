"""Bounded local orchestrator for the teaching atelier.

A single transient worker drains a small in-memory queue. No remote transport,
arbitrary code, automatic training or GPU allocation. Running tasks cannot be
forcibly cancelled; queued tasks can. Limits are admission controls, not OS quotas.
"""
from collections import OrderedDict
from threading import Lock, Thread
from uuid import uuid4

from . import professor_infinity_distributed as distributed
from . import professor_infinity_benchmark as benchmark
from . import professor_infinity_footprint as footprint

MAX_ACTIVE = 4
MAX_RECORDS = 24
TERMINAL = {"completed", "failed", "cancelled"}

class Busy(Exception):
    pass

class Orchestrator:
    def __init__(self):
        self._lock = Lock()
        self._jobs = OrderedDict()
        self._worker = None

    def submit(self, kind, *, values=None, iterations=None):
        if kind in ("sum", "sum_squares"):
            if iterations is not None or type(values) is not list or not 1 <= len(values) <= 256:
                raise ValueError("Invalid arithmetic task")
            job = distributed.prepare(values, operation=kind, shards=min(4,len(values)))
            action = lambda: distributed.Controller().execute(job)
        elif kind == "benchmark":
            if values is not None or type(iterations) is not int or not 1 <= iterations <= 30:
                raise ValueError("Invalid benchmark task")
            action = lambda: benchmark.benchmark(iterations=iterations, workers=1, warmup=1)
        elif kind == "footprint":
            if values is not None or iterations is not None:
                raise ValueError("Invalid footprint task")
            action = footprint.report
        else:
            raise ValueError("Unsupported task")
        with self._lock:
            if sum(j["status"] not in TERMINAL for j in self._jobs.values()) >= MAX_ACTIVE:
                raise Busy("Local task queue full")
            while len(self._jobs) >= MAX_RECORDS:
                victim = next(k for k,v in self._jobs.items() if v["status"] in TERMINAL)
                del self._jobs[victim]
            key = uuid4().hex
            self._jobs[key] = {"id":key,"kind":kind,"status":"queued","result":None,
                               "action":action}
            if self._worker is None:
                self._worker = Thread(target=self._drain, daemon=True, name="sp-local-compute")
                try:
                    self._worker.start()
                except RuntimeError:
                    self._worker=None
                    del self._jobs[key]
                    raise
            return self._public(self._jobs[key])

    @staticmethod
    def _public(job):
        return {k:v for k,v in job.items() if k!="action"}

    def _drain(self):
        while True:
            with self._lock:
                job = next((j for j in self._jobs.values() if j["status"]=="queued"),None)
                if job is None:
                    self._worker=None
                    return
                job["status"]="running"
                action=job.pop("action")
            try:
                result=action()
                status="completed"
                if job["kind"]=="benchmark" and result["total_errors"]:
                    status="failed"
            except Exception:
                result=None
                status="failed"
            with self._lock:
                job["result"]=result
                job["status"]=status

    def get(self, key):
        with self._lock:
            if key not in self._jobs:
                raise KeyError(key)
            return self._public(self._jobs[key])

    def cancel(self,key):
        with self._lock:
            if key not in self._jobs:
                raise KeyError(key)
            job=self._jobs[key]
            if job["status"]!="queued":
                raise Busy("Only queued tasks can be cancelled")
            job["status"]="cancelled"
            job.pop("action")
            return self._public(job)
