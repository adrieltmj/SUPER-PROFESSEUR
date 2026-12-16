"""Supervised local HTTP adapter. Child isolation is not an OS sandbox."""
import json
import math
import re
import subprocess
import sys
from .sapiens_v7_thermal_guard import THERMAL_GUARD, monitor
from .sapiens_v7_mobile import ThermalUnavailable

MAX_INPUT = 160000
MAX_OUTPUT = 160000


class WorkerFailure(Exception):
    pass


def _validate(payload):
    if not isinstance(payload, dict) or set(payload) != {'model','prompt','stream','options'}:
        raise WorkerFailure('Invalid worker request')
    model, prompt, options = payload['model'], payload['prompt'], payload['options']
    if (not isinstance(model, str) or not re.fullmatch(r'[a-zA-Z0-9][a-zA-Z0-9._:/-]{0,99}', model)
            or not isinstance(prompt, str) or not 1 <= len(prompt) <= 12000
            or payload['stream'] is not False or not isinstance(options, dict)
            or set(options) != {'num_predict'} or type(options['num_predict']) is not int
            or not 1 <= options['num_predict'] <= 4096):
        raise WorkerFailure('Invalid worker request')


def _invoke(command, data, timeout):
    # Private helper: production only calls the fixed module below, never user commands.
    if type(timeout) not in (int,float) or not math.isfinite(timeout) or not 0 < timeout <= 120:
        raise ValueError('Invalid worker deadline')
    try:
        THERMAL_GUARD.check()
        with subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                              stderr=subprocess.DEVNULL, shell=False) as child:
            try:
                with monitor(child.kill):
                    out, _ = child.communicate(data, timeout=timeout)
            except BaseException:
                if child.poll() is None:
                    child.kill()
                child.communicate()  # reap before releasing the compute reservation
                raise
            if child.returncode != 0 or len(out) > MAX_OUTPUT:
                raise WorkerFailure('Local worker failed')
    except ThermalUnavailable as exc:
        raise WorkerFailure('Local thermal admission interrupted') from exc
    except subprocess.TimeoutExpired as exc:
        raise WorkerFailure('Local worker deadline exceeded') from exc
    except OSError as exc:
        raise WorkerFailure('Local worker unavailable') from exc
    return out


def isolated_transport(payload):
    _validate(payload)
    data = json.dumps(payload, ensure_ascii=True).encode('ascii')
    if len(data) > MAX_INPUT:
        raise WorkerFailure('Worker request too large')
    out = _invoke([sys.executable, '-m', 'super_professeur.sapiens_v7_transport_worker'], data, 16)
    try:
        result = json.loads(out)
    except (ValueError, RecursionError) as exc:
        raise WorkerFailure('Invalid worker response') from exc
    if not isinstance(result, dict) or set(result) != {'response','done'}:
        raise WorkerFailure('Invalid worker response')
    return result


def main():
    try:
        raw = sys.stdin.buffer.read(MAX_INPUT+1)
        if len(raw) > MAX_INPUT:
            return 2
        payload = json.loads(raw)
        _validate(payload)
        from .providers import transport
        from .sapiens_v7_host_lease import host_lease
        with host_lease():
            result = transport(payload)
        if not isinstance(result, dict) or result.get('done') is not True:
            return 2
        text = result.get('response')
        if not isinstance(text, str) or not text.strip() or len(text) > 20000:
            return 2
        encoded = json.dumps({'response':text,'done':True},ensure_ascii=False).encode('utf-8')
        if len(encoded) > MAX_OUTPUT:
            return 2
        sys.stdout.buffer.write(encoded)
        return 0
    except Exception:
        # No prompt, token, traceback or upstream response on the protocol stream.
        return 2


if __name__ == '__main__':
    raise SystemExit(main())
