"""Experimental local accelerator dispatch. No normal API activation."""
import json
import os
import sys
from contextlib import redirect_stdout
from .sapiens_v7_accelerator import (validate as validate_base, generate_device,
                                    generate_cpu, AcceleratorUnavailable)
from .sapiens_v7_cpu_worker import checked_response
from .sapiens_v7_gpu_plan import gpu_preflight
from .sapiens_resources import require_cpu_preflight, available_ram
from .sapiens_v7_host_lease import host_lease
from .sapiens_v7_transport_worker import _invoke, WorkerFailure, MAX_INPUT, MAX_OUTPUT

BACKENDS = ('cuda', 'rocm', 'mps')


def validate(payload):
    if not isinstance(payload, dict) or set(payload) != {'cpu','device','allow_cpu_fallback','backend'}:
        raise WorkerFailure('Invalid universal compute request')
    if payload['backend'] not in (*BACKENDS,'auto','android'):
        raise WorkerFailure('Invalid backend')
    return validate_base({k:v for k,v in payload.items() if k!='backend'})


def probe(backend, device, model):
    try:
        import torch
        if backend in ('cuda','rocm'):
            hip = bool(getattr(torch.version,'hip',None))
            cuda = bool(getattr(torch.version,'cuda',None))
            if (backend=='rocm' and not hip) or (backend=='cuda' and (hip or not cuda)):
                raise AcceleratorUnavailable('Runtime mismatch')
            if not torch.cuda.is_available() or device >= torch.cuda.device_count():
                raise AcceleratorUnavailable('Device unavailable')
            free,total = torch.cuda.mem_get_info(device)
            target = f'cuda:{device}'  # HIP uses the same PyTorch device syntax.
        elif backend=='mps':
            if device!=0 or not torch.backends.mps.is_available():
                raise AcceleratorUnavailable('MPS unavailable')
            total = torch.mps.recommended_max_memory()
            used = torch.mps.driver_allocated_memory()
            ram = available_ram()
            if any(type(x) is not int or x<0 for x in (total,used,ram)) or used>total:
                raise AcceleratorUnavailable('Unknown unified memory budget')
            free = min(total-used,ram)
            target = 'mps'
        else:
            raise AcceleratorUnavailable('Unsupported backend')
    except (ImportError, OSError, RuntimeError, AttributeError) as exc:
        raise AcceleratorUnavailable('Accelerator probe failed') from exc
    if not gpu_preflight(model,[{'vram_available_bytes':free,'vram_total_bytes':total}],16)['memory_candidates']:
        raise AcceleratorUnavailable('Insufficient estimated accelerator memory')
    return target,torch


def execute(payload, *, preflight=require_cpu_preflight, inspect=probe,
            gpu=generate_device, cpu=generate_cpu):
    request=validate(payload)
    p, selected = payload['cpu'],payload['backend']
    preflight(p['model'])
    choices=BACKENDS if selected=='auto' else () if selected=='android' else (selected,)
    for backend in choices:
        try:
            target,runtime=inspect(backend,payload['device'],p['model'])
        except AcceleratorUnavailable:
            continue
        result=gpu(p,request,target,runtime)  # No fallback after allocation starts.
        break
    else:
        if not payload['allow_cpu_fallback']:
            raise AcceleratorUnavailable('No permitted accelerator available')
        preflight(p['model'])
        result=cpu(p,request)
        backend='cpu'
    return {'result':checked_response(result,p),'backend':backend,
            'fallback':backend=='cpu','hardware_qualified':False}


def check_report(report,payload):
    if not isinstance(report,dict) or set(report)!={'result','backend','fallback','hardware_qualified'}:
        raise WorkerFailure('Invalid accelerator report')
    backend=report['backend']; selected=payload['backend']
    if (backend not in (*BACKENDS,'cpu') or report['hardware_qualified'] is not False
            or report['fallback'] is not (backend=='cpu')
            or (backend=='cpu' and not payload['allow_cpu_fallback'])
            or (backend!='cpu' and selected not in ('auto',backend))):
        raise WorkerFailure('Invalid accelerator report')
    checked_response(report['result'],payload['cpu'])
    return report


def run_experiment(payload, *, authorized=False):
    if authorized is not True:
        raise WorkerFailure('Explicit local experiment authorization required')
    validate(payload)
    require_cpu_preflight(payload['cpu']['model'])
    raw=json.dumps(payload,ensure_ascii=True).encode('ascii')
    if len(raw)>MAX_INPUT:
        raise WorkerFailure('Accelerator request too large')
    out=_invoke([sys.executable,'-m','super_professeur.sapiens_v7_universal_compute'],raw,120)
    try:
        return check_report(json.loads(out),payload)
    except (ValueError,RecursionError) as exc:
        raise WorkerFailure('Invalid accelerator report') from exc


def main():
    try:
        raw=sys.stdin.buffer.read(MAX_INPUT+1)
        if len(raw)>MAX_INPUT:return 2
        payload=json.loads(raw)
        validate(payload)
        os.environ['HF_HUB_OFFLINE']='1'
        os.environ['TRANSFORMERS_OFFLINE']='1'
        os.environ['PYTORCH_ENABLE_MPS_FALLBACK']='0'
        with host_lease(),redirect_stdout(sys.stderr):
            report=execute(payload)
        out=json.dumps(report,ensure_ascii=False).encode('utf-8')
        if len(out)>MAX_OUTPUT:return 2
        sys.stdout.buffer.write(out)
        return 0
    except Exception:
        return 2


if __name__=='__main__':
    raise SystemExit(main())
