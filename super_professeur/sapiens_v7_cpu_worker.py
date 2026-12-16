"""One-shot supervised qualified CPU inference; local checkpoint only."""
import asyncio
from contextlib import redirect_stdout
import json
import os
import re
import sys
from .contracts import ModelRequest, ModelResponse
from .providers import ProviderError
from .sapiens_cpu import MODELS
from .sapiens_resources import require_cpu_preflight
from .sapiens_v7_compute_gate import LOCAL_COMPUTE, ComputeBusy
from .sapiens_v7_transport_worker import _invoke, WorkerFailure, MAX_INPUT, MAX_OUTPUT


def validate(payload):
    if not isinstance(payload, dict) or set(payload) != {'model', 'revision', 'instruction', 'max_output_tokens'}:
        raise WorkerFailure('Invalid CPU request')
    model, revision, prompt, tokens = (payload[k] for k in ('model', 'revision', 'instruction', 'max_output_tokens'))
    if (not isinstance(model, str) or model not in MODELS or not isinstance(revision, str)
            or not re.fullmatch(r'[0-9a-f]{40}', revision) or not isinstance(prompt, str)
            or not prompt.strip() or len(prompt) > 12000 or type(tokens) is not int or not 1 <= tokens <= 384):
        raise WorkerFailure('Invalid CPU request')
    return ModelRequest(prompt, tokens)


def execute(payload, preflight=None, factory=None):
    request = validate(payload)
    if preflight is None:
        preflight = require_cpu_preflight
    if factory is None:
        from .sapiens_cpu import CPUModel
        factory = CPUModel
    preflight(payload['model'])
    model = factory(payload['model'], payload['revision'], allow_download=False)
    result = model._generate(request)
    return checked_response({'text': result.text, 'provider': result.provider}, payload)


def checked_response(result, payload):
    if (not isinstance(result, dict) or set(result) != {'text', 'provider'}
            or not isinstance(result['text'], str) or not result['text'].strip()
            or len(result['text']) > 20000 or result['provider'] != payload['model']+'@'+payload['revision']):
        raise WorkerFailure('Invalid CPU response')
    return result


def supervised_generate(payload):
    validate(payload)
    require_cpu_preflight(payload['model'])
    raw = json.dumps(payload, ensure_ascii=True).encode('ascii')
    if len(raw) > MAX_INPUT:
        raise WorkerFailure('CPU request too large')
    out = _invoke([sys.executable, '-m', 'super_professeur.sapiens_v7_cpu_worker'], raw, 120)
    try:
        result = checked_response(json.loads(out), payload)
    except (ValueError, RecursionError) as exc:
        raise WorkerFailure('Invalid CPU response') from exc
    return ModelResponse(result['text'], result['provider'])


class SupervisedCPUModel:
    """Normal qualified API provider; does not load model weights in the parent."""
    def __init__(self, name, revision, *, gate=None, runner=None):
        validate({'model': name, 'revision': revision, 'instruction': 'preflight', 'max_output_tokens': 1})
        self.name, self.revision = name, revision
        self.gate = LOCAL_COMPUTE if gate is None else gate
        self.runner = supervised_generate if runner is None else runner

    async def generate(self, request):
        if type(request.max_output_tokens) is not int:
            raise ProviderError('Invalid CPU token budget')
        payload = {'model': self.name, 'revision': self.revision, 'instruction': request.instruction,
                   'max_output_tokens': min(384, request.max_output_tokens)}
        try:
            validate(payload)
            return await self.gate.run(self.runner, payload, timeout=130, exclusive=True)
        except ComputeBusy as exc:
            raise ProviderError('Local compute capacity unavailable') from exc
        except (WorkerFailure, RuntimeError, ValueError, TimeoutError) as exc:
            raise ProviderError('Supervised CPU operation failed') from exc


def main():
    try:
        raw = sys.stdin.buffer.read(MAX_INPUT+1)
        if len(raw) > MAX_INPUT:
            return 2
        payload = json.loads(raw)
        validate(payload)
        os.environ['HF_HUB_OFFLINE'] = '1'
        os.environ['TRANSFORMERS_OFFLINE'] = '1'
        # Keep Python library prints out of the structured protocol.
        from .sapiens_v7_host_lease import host_lease
        with host_lease(), redirect_stdout(sys.stderr):
            result = execute(payload)
        encoded = json.dumps(result, ensure_ascii=False).encode('utf-8')
        if len(encoded) > MAX_OUTPUT:
            return 2
        sys.stdout.buffer.write(encoded)
        return 0
    except Exception:
        return 2


if __name__ == '__main__':
    raise SystemExit(main())
