"""T. INFINITY 193: bounded, explicitly approved distributed arithmetic.

The transport is injected by the operator; this module never opens sockets.
Cost estimates are admission limits, not provider billing guarantees.
Only bounded integer arithmetic is supported; no files, code or training data.
"""
from dataclasses import dataclass
from hashlib import sha256
import json
from threading import Lock
from time import monotonic
from uuid import uuid4

MAX_VALUES = 4096
MAX_ABS = 10**9
MAX_SHARDS = 16
MAX_ESTIMATE = 10_000_000  # USD millionths, policy ceiling, not an actual charge

def _int(value, low, high):
    if type(value) is not int or not low <= value <= high:
        raise ValueError("integer outside permitted range")
    return value

def _values(values):
    if not isinstance(values, (tuple, list)) or not 1 <= len(values) <= MAX_VALUES:
        raise ValueError("invalid value count")
    return tuple(_int(v, -MAX_ABS, MAX_ABS) for v in values)

def _canonical(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("ascii")

def _digest(obj):
    return sha256(_canonical(obj)).hexdigest()

@dataclass(frozen=True)
class Job:
    job_id: str
    values: tuple[int, ...]
    operation: str
    shards: int
    estimated_microusd: int
    timeout_seconds: int

    @property
    def fingerprint(self):
        return _digest({"id": self.job_id, "values": self.values, "operation": self.operation,
                        "shards": self.shards, "estimate": self.estimated_microusd,
                        "timeout": self.timeout_seconds})

def prepare(values, *, operation="sum", shards=2, estimated_microusd=0, timeout_seconds=30):
    data = _values(values)
    if operation not in ("sum", "sum_squares"):
        raise ValueError("unsupported operation")
    _int(shards, 1, min(MAX_SHARDS, len(data)))
    _int(estimated_microusd, 0, MAX_ESTIMATE)
    _int(timeout_seconds, 1, 120)
    return Job(uuid4().hex, data, operation, shards, estimated_microusd, timeout_seconds)

def split(job):
    size, extra = divmod(len(job.values), job.shards)
    offset = 0
    for i in range(job.shards):
        end = offset + size + (i < extra)
        payload = {"job_id": job.job_id, "shard": i, "operation": job.operation,
                   "values": list(job.values[offset:end])}
        yield {**payload, "digest": _digest(payload)}
        offset = end

def compute_shard(request):
    if type(request) is not dict or set(request) != {"job_id", "shard", "operation", "values", "digest"}:
        raise ValueError("invalid shard schema")
    jid = request["job_id"]
    if not isinstance(jid, str) or len(jid) != 32 or any(c not in "0123456789abcdef" for c in jid):
        raise ValueError("invalid job id")
    _int(request["shard"], 0, MAX_SHARDS - 1)
    values = _values(request["values"])
    op = request["operation"]
    if op not in ("sum", "sum_squares"):
        raise ValueError("unsupported operation")
    payload = {k: request[k] for k in ("job_id", "shard", "operation", "values")}
    if _digest(payload) != request["digest"]:
        raise ValueError("shard integrity mismatch")
    result = sum(values) if op == "sum" else sum(v*v for v in values)
    return {"job_id": jid, "shard": request["shard"], "digest": request["digest"], "result": result}

def _validated(job):
    if type(job) is not Job:
        raise ValueError("invalid job")
    if not isinstance(job.job_id, str) or len(job.job_id) != 32 or any(c not in "0123456789abcdef" for c in job.job_id):
        raise ValueError("invalid job id")
    if type(job.values) is not tuple:
        raise ValueError("job values must be immutable")
    _values(job.values)
    if job.operation not in ("sum", "sum_squares"):
        raise ValueError("unsupported operation")
    _int(job.shards, 1, min(MAX_SHARDS, len(job.values)))
    _int(job.estimated_microusd, 0, MAX_ESTIMATE)
    _int(job.timeout_seconds, 1, 120)

class Controller:
    """One controller per trusted operator/session. No persistence or network by default."""
    def __init__(self, *, remote_allowed=False, budget_microusd=0, transport=None, destination=None):
        if type(remote_allowed) is not bool:
            raise ValueError("remote_allowed must be bool")
        if remote_allowed and (not callable(transport) or not isinstance(destination, str) or not 1 <= len(destination) <= 200):
            raise ValueError("operator transport and destination required")
        self._transport = transport
        self._destination = destination
        self._allowed = remote_allowed
        self._remaining = _int(budget_microusd, 0, MAX_ESTIMATE)
        self._approvals = {}
        self._used = set()
        self._lock = Lock()

    @property
    def remaining_microusd(self):
        with self._lock:
            return self._remaining

    def approve(self, job, *, confirmed_fingerprint, confirmed_destination, consent=False):
        """Call only after trusted UI displays data, destination and estimated cost."""
        _validated(job)
        if not self._allowed or consent is not True or confirmed_fingerprint != job.fingerprint or confirmed_destination != self._destination:
            raise PermissionError("explicit remote approval required")
        with self._lock:
            if job.job_id in self._used or job.job_id in self._approvals:
                raise PermissionError("job already approved or used")
            if len(self._used) + len(self._approvals) >= 1024:
                raise RuntimeError("session job cap reached")
            if job.estimated_microusd > self._remaining:
                raise PermissionError("estimated budget exceeded")
            self._approvals[job.job_id] = job.fingerprint

    def execute(self, job, *, remote=False):
        _validated(job)
        if type(remote) is not bool:
            raise ValueError("remote must be bool")
        if not remote:
            return {"result": sum(compute_shard(s)["result"] for s in split(job)),
                    "mode": "local", "shards": job.shards}
        with self._lock:
            if not self._allowed or self._approvals.get(job.job_id) != job.fingerprint:
                raise PermissionError("remote job not approved")
            if job.estimated_microusd > self._remaining:
                raise PermissionError("estimated budget exceeded")
            # Reserve once before dispatch. No automatic refund, retry or fallback.
            self._remaining -= job.estimated_microusd
            del self._approvals[job.job_id]
            self._used.add(job.job_id)
        deadline = monotonic() + job.timeout_seconds
        total = 0
        for request in split(job):
            remaining = deadline - monotonic()
            if remaining <= 0:
                raise TimeoutError("job deadline exceeded")
            expected = compute_shard(request)
            response = self._transport(request, remaining)
            if monotonic() >= deadline:
                raise TimeoutError("job deadline exceeded")
            if (type(response) is not dict or set(response) != set(expected)
                    or type(response["result"]) is not int or type(response["shard"]) is not int
                    or response != expected):
                raise ValueError("remote result verification failed")
            total += response["result"]
        return {"result": total, "mode": "remote_verified", "shards": job.shards,
                "reserved_estimate_microusd": job.estimated_microusd}
