"""Opt-in, bounded CPU checkpoint reuse; no model starts until a request."""
import json
import multiprocessing as mp
import os
from threading import Lock, Timer
from .contracts import ModelResponse
from .sapiens_v7_thermal_guard import THERMAL_GUARD, monitor
from .sapiens_v7_mobile import ThermalUnavailable
from .sapiens_v7_cpu_worker import validate, checked_response
from .sapiens_v7_transport_worker import WorkerFailure, MAX_INPUT, MAX_OUTPUT
from .sapiens_resources import require_cpu_preflight
from .sapiens_v7_titan_host import host_profile, MIB


def warm_child(pipe, idle, max_jobs):
    from .sapiens_v7_host_lease import host_lease
    try:
        with host_lease():
            _warm_child(pipe, idle, max_jobs)
    finally:
        pipe.close()


def _warm_child(pipe, idle, max_jobs):
    os.environ['HF_HUB_OFFLINE'] = '1'
    os.environ['TRANSFORMERS_OFFLINE'] = '1'
    from .sapiens_v7_mobile import require_thermal_admission
    model = identity = None
    try:
        for _ in range(max_jobs):
            if not pipe.poll(idle):
                return
            p = json.loads(pipe.recv_bytes(MAX_INPUT))
            request = validate(p)
            require_thermal_admission()
            key = (p['model'], p['revision'])
            if model is None:
                require_cpu_preflight(key[0])
                from .sapiens_cpu import CPUModel
                model = CPUModel(*key, allow_download=False)
                identity = key
            elif identity != key:
                raise WorkerFailure('Checkpoint changed')
            ram = host_profile().available_ram
            if ram is None or ram < 512*MIB:
                raise WorkerFailure('Insufficient memory headroom')
            admission = require_thermal_admission()
            r = model._generate(request)
            out = json.dumps(checked_response({'text':r.text,'provider':r.provider},p),ensure_ascii=False).encode()
            if len(out)>MAX_OUTPUT:
                raise WorkerFailure('Response too large')
            pipe.send_bytes(out)
            if not admission['allow_warm_reuse']:
                return
    except Exception:
        return
    finally:
        pipe.close()


class WarmCPU:
    """One child per provider, no queue; called under exclusive ComputeGate."""
    def __init__(self, *, idle=15, max_jobs=4, timeout=120, target=warm_child,
                 preflight=require_cpu_preflight, resources=host_profile):
        if not (0 < idle <= 30 and type(max_jobs) is int and 1 <= max_jobs <= 8 and 0 < timeout <= 120):
            raise ValueError('Invalid warm worker limits')
        self.idle, self.max_jobs, self.timeout = idle, max_jobs, timeout
        self.target, self.preflight, self.resources = target, preflight, resources
        self.lock = Lock()
        self.process = self.pipe = self.identity = None
        self.jobs = 0
        self.closed = False

    def _dispose(self):
        p, pipe = self.process, self.pipe
        self.process = self.pipe = self.identity = None
        self.jobs = 0
        if pipe is not None:
            pipe.close()
        if p is not None:
            if p.is_alive():
                p.kill()
            p.join()
            p.close()

    def close(self):
        with self.lock:
            self.closed = True
            self._dispose()

    def __call__(self, payload):
        validate(payload)
        raw = json.dumps(payload, ensure_ascii=True).encode('ascii')
        if len(raw)>MAX_INPUT:
            raise WorkerFailure('CPU request too large')
        key = (payload['model'],payload['revision'])
        with self.lock:
            if self.closed:
                raise WorkerFailure('Worker closed')
            if self.process is not None and (not self.process.is_alive() or self.identity != key or self.jobs >= self.max_jobs):
                self._dispose()
            try:
                THERMAL_GUARD.check()
            except ThermalUnavailable as exc:
                self._dispose()
                raise WorkerFailure('Local thermal admission refused') from exc
            ram = self.resources().available_ram
            if ram is None or ram < 512*MIB:
                self._dispose()
                raise WorkerFailure('Insufficient memory headroom')
            if self.process is None:
                self.preflight(key[0])
                ctx = mp.get_context('spawn')
                parent, child = ctx.Pipe()
                p = ctx.Process(target=self.target,args=(child,self.idle,self.max_jobs),daemon=True)
                try:
                    p.start()
                except BaseException:
                    parent.close(); child.close()
                    raise
                child.close()
                self.process,self.pipe,self.identity = p,parent,key
            p = self.process
            # Watchdog also covers a blocked pipe write or incomplete response.
            def expire():
                try:
                    if p.is_alive():p.kill()
                except (OSError, ValueError):
                    pass
            timer = Timer(self.timeout,expire)
            timer.daemon = True
            timer.start()
            try:
                with monitor(expire):
                    self.pipe.send_bytes(raw)
                    result = checked_response(json.loads(self.pipe.recv_bytes(MAX_OUTPUT)),payload)
                self.jobs += 1
            except Exception as exc:
                timer.cancel();timer.join()
                self._dispose()
                raise WorkerFailure('Warm CPU operation failed') from exc
            finally:
                timer.cancel();timer.join()
            if self.jobs >= self.max_jobs:
                self._dispose()
            return ModelResponse(result['text'],result['provider'])
