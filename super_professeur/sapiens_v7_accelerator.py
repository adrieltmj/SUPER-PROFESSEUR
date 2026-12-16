"""Experimental local CUDA execution, not a qualified API provider."""
import json
import os
import sys
from contextlib import redirect_stdout
from .sapiens_v7_cpu_worker import validate as validate_cpu, checked_response
from .sapiens_v7_gpu_plan import gpu_preflight
from .sapiens_resources import require_cpu_preflight
from .sapiens_v7_transport_worker import _invoke, WorkerFailure, MAX_INPUT, MAX_OUTPUT
from .sapiens_v7_host_lease import host_lease


class AcceleratorUnavailable(WorkerFailure):
    pass


def validate(payload):
    if not isinstance(payload, dict) or set(payload) != {'cpu', 'device', 'allow_cpu_fallback'}:
        raise WorkerFailure('Invalid accelerator request')
    if type(payload['device']) is not int or not 0 <= payload['device'] < 64 or type(payload['allow_cpu_fallback']) is not bool:
        raise WorkerFailure('Invalid accelerator selection')
    return validate_cpu(payload['cpu'])


def probe_cuda(device, model):
    try:
        import torch
        if not torch.version.cuda or not torch.cuda.is_available() or device >= torch.cuda.device_count():
            raise AcceleratorUnavailable('CUDA unavailable')
        free, total = torch.cuda.mem_get_info(device)
    except (ImportError, OSError, RuntimeError, AttributeError) as exc:
        raise AcceleratorUnavailable('CUDA probe failed') from exc
    if not gpu_preflight(model, [{'vram_available_bytes':free,'vram_total_bytes':total}],16)['memory_candidates']:
        raise AcceleratorUnavailable('Insufficient estimated VRAM')
    return torch


def generate_cuda(p, request, device, torch):
    return generate_device(p, request, f'cuda:{device}', torch)


def generate_device(p, request, target, torch):
    from transformers import AutoModelForCausalLM, AutoTokenizer
    options = dict(revision=p['revision'], trust_remote_code=False, local_files_only=True)
    tokenizer = AutoTokenizer.from_pretrained(p['model'], **options)
    model = AutoModelForCausalLM.from_pretrained(p['model'], use_safetensors=True,
                                                torch_dtype=torch.float16, **options).to(target).eval()
    prompt = tokenizer.apply_chat_template([{'role':'user','content':request.instruction}], tokenize=False, add_generation_prompt=True)
    inputs = tokenizer(prompt, return_tensors='pt', add_special_tokens=False)
    n = inputs['input_ids'].shape[-1]
    if n > 3072:
        raise WorkerFailure('Context exceeds diagnostic bound')
    inputs = {k:v.to(target) for k,v in inputs.items()}
    with torch.inference_mode():
        output = model.generate(**inputs, max_new_tokens=request.max_output_tokens, do_sample=False,
                                pad_token_id=tokenizer.eos_token_id)
    return {'text':tokenizer.decode(output[0,n:],skip_special_tokens=True).strip(),
            'provider':p['model']+'@'+p['revision']}


def generate_cpu(p, request):
    from .sapiens_cpu import CPUModel
    result = CPUModel(p['model'],p['revision'],allow_download=False)._generate(request)
    return {'text':result.text,'provider':result.provider}


def execute(payload, *, preflight=require_cpu_preflight, probe=probe_cuda,
            gpu=generate_cuda, cpu=generate_cpu):
    request = validate(payload)
    p, device = payload['cpu'], payload['device']
    # CPU-sized host headroom required even when GPU weights are FP16.
    preflight(p['model'])
    try:
        runtime = probe(device,p['model'])
    except AcceleratorUnavailable:
        if not payload['allow_cpu_fallback']:
            raise
        preflight(p['model'])
        result = cpu(p,request)
        backend = 'cpu'
    else:
        # Never retry on CPU after GPU allocation, generation failure or timeout.
        result = gpu(p,request,device,runtime)
        backend = 'cuda'
    return {'result':checked_response(result,p),'backend':backend,
            'fallback':backend=='cpu','hardware_qualified':False}


def check_report(report,payload):
    if (not isinstance(report,dict) or set(report)!={'result','backend','fallback','hardware_qualified'}
            or report['backend'] not in ('cpu','cuda') or report['hardware_qualified'] is not False
            or report['fallback'] is not (report['backend']=='cpu')
            or (report['fallback'] and not payload['allow_cpu_fallback'])):
        raise WorkerFailure('Invalid accelerator report')
    checked_response(report['result'],payload['cpu'])
    return report


def run_experiment(payload, *, authorized=False):
    """Explicit local operator entry point; never called by the normal API."""
    if authorized is not True:
        raise WorkerFailure('Explicit local experiment authorization required')
    validate(payload)
    require_cpu_preflight(payload['cpu']['model'])
    raw = json.dumps(payload,ensure_ascii=True).encode('ascii')
    if len(raw)>MAX_INPUT:
        raise WorkerFailure('Accelerator request too large')
    out = _invoke([sys.executable,'-m','super_professeur.sapiens_v7_accelerator'],raw,120)
    try:
        return check_report(json.loads(out),payload)
    except (ValueError,RecursionError) as exc:
        raise WorkerFailure('Invalid accelerator report') from exc


def main():
    try:
        raw = sys.stdin.buffer.read(MAX_INPUT+1)
        if len(raw)>MAX_INPUT:
            return 2
        payload = json.loads(raw)
        validate(payload)
        os.environ['HF_HUB_OFFLINE']='1'
        os.environ['TRANSFORMERS_OFFLINE']='1'
        with host_lease(), redirect_stdout(sys.stderr):
            report = execute(payload)
        out = json.dumps(report,ensure_ascii=False).encode('utf-8')
        if len(out)>MAX_OUTPUT:
            return 2
        sys.stdout.buffer.write(out)
        return 0
    except Exception:
        return 2


if __name__=='__main__':
    raise SystemExit(main())
