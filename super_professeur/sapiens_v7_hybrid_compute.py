"""Bounded local mixed-backend batch; no tensor splitting or mobile GPU runtime."""
import json
import re
import sys
import time
from .sapiens_v7_cpu_worker import validate as validate_cpu, checked_response
from .sapiens_v7_universal_compute import validate as validate_accelerator, check_report
from .sapiens_v7_transport_worker import _invoke, WorkerFailure, MAX_INPUT
from .sapiens_resources import require_cpu_preflight


def validate_batch(batch):
    if (not isinstance(batch, dict) or set(batch) != {'jobs','deadline_seconds'}
            or type(batch['deadline_seconds']) is not int or not 1 <= batch['deadline_seconds'] <= 120
            or not isinstance(batch['jobs'], list) or not 1 <= len(batch['jobs']) <= 4):
        raise WorkerFailure('Invalid local batch')
    ids = set()
    tokens = 0
    for job in batch['jobs']:
        if (not isinstance(job, dict) or set(job) != {'id','kind','payload'}
                or not isinstance(job['id'], str) or not re.fullmatch(r'[a-zA-Z0-9_-]{1,32}',job['id'])
                or job['id'] in ids or job['kind'] not in ('cpu','accelerator')):
            raise WorkerFailure('Invalid local job')
        ids.add(job['id'])
        p = job['payload']
        request = validate_cpu(p) if job['kind']=='cpu' else validate_accelerator(p)
        tokens += request.max_output_tokens
        if len(json.dumps(p,ensure_ascii=True).encode('ascii')) > MAX_INPUT:
            raise WorkerFailure('Job too large')
    if tokens > 768:
        raise WorkerFailure('Batch token budget exceeded')


def run_batch(batch, *, authorized=False, preflight=None, invoke=None, clock=None):
    """Sequential independent jobs. Stop on first failure; no automatic retry."""
    if authorized is not True:
        raise WorkerFailure('Explicit local experiment authorization required')
    validate_batch(batch)
    preflight = require_cpu_preflight if preflight is None else preflight
    invoke = _invoke if invoke is None else invoke
    clock = time.monotonic if clock is None else clock
    # Freeze validated JSON so callers cannot mutate future jobs during execution.
    batch = json.loads(json.dumps(batch, ensure_ascii=True))
    validate_batch(batch)
    end = clock() + batch['deadline_seconds']
    records = []
    for job in batch['jobs']:
        p = job['payload']
        is_cpu = job['kind']=='cpu'
        preflight(p['model'] if is_cpu else p['cpu']['model'])
        remaining = end-clock()
        if remaining <= 0:
            raise WorkerFailure('Batch deadline exceeded')
        module = 'sapiens_v7_cpu_worker' if is_cpu else 'sapiens_v7_universal_compute'
        out = invoke([sys.executable,'-m','super_professeur.'+module],
                     json.dumps(p,ensure_ascii=True).encode('ascii'), min(120,remaining))
        if clock() >= end:
            raise WorkerFailure('Batch deadline exceeded')
        try:
            report = json.loads(out)
            if is_cpu:
                result = checked_response(report,p)
                backend, fallback = 'cpu', False
            else:
                checked = check_report(report,p)
                result, backend, fallback = checked['result'], checked['backend'], checked['fallback']
        except (ValueError,RecursionError) as exc:
            raise WorkerFailure('Invalid local job response') from exc
        records.append({'id':job['id'],'backend':backend,'fallback':fallback,'result':result})
    return {'records':records,'sequential':True,'tensor_split':False,
            'hardware_qualified':False,'remote_execution_authorized':False}
