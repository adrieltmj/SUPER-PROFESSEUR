"""Trusted resource probes and conservative inference admission; not a hypervisor."""
import errno
import json
import os
from pathlib import Path
import resource
import subprocess
import sys
import tempfile

MIB = 1024**2


def hardware():
    """Visible Linux limits only; parent cgroups and shared workloads may reduce capacity."""
    root = Path('/sys/fs/cgroup')
    if Path('/proc/self/cgroup').read_text().strip() != '0::/':
        raise ValueError('unsupported cgroup layout; measure effective limits externally')
    memory = int(next(line.split()[1] for line in Path('/proc/meminfo').read_text().splitlines()
                      if line.startswith('MemAvailable:'))) * 1024
    limit = (root/'memory.max').read_text().strip()
    if limit != 'max':
        memory = min(memory, max(0, int(limit)-int((root/'memory.current').read_text())))
    quota, period = (root/'cpu.max').read_text().split()
    cpus = len(os.sched_getaffinity(0))
    if quota != 'max':
        cpus = min(cpus, max(1, int(quota)//int(period)))
    return {'available_ram_bytes': memory, 'cpu_threads': cpus,
            'gpu_verified': False, 'kvm_device_present': Path('/dev/kvm').exists()}


def admission(weights_bytes, kv_bytes_per_token, prompt_tokens, output_tokens, *,
              available_ram_bytes, cpu_threads):
    """CPU-only estimate. Caller provides verified GGUF size and KV layout.

    Reserve 25% of visible RAM plus at least 1 GiB runtime overhead. No silent
    context truncation, automatic quantization, GPU offload or model loading.
    """
    values = (weights_bytes, kv_bytes_per_token, prompt_tokens, output_tokens,
              available_ram_bytes, cpu_threads)
    if any(type(v) is not int or v <= 0 for v in values):
        raise ValueError('positive integer resource measurements required')
    if (weights_bytes > 128*1024**3 or kv_bytes_per_token > 64*MIB
            or prompt_tokens + output_tokens > 131072 or cpu_threads > 4096):
        raise ValueError('resource inputs exceed bounds')
    required_context = prompt_tokens + output_tokens
    context = max(1024, ((required_context+1023)//1024)*1024)
    overhead = max(1024*MIB, (weights_bytes+9)//10)
    estimate = weights_bytes + overhead + context*kv_bytes_per_token
    budget = available_ram_bytes*3//4
    return {'admitted_estimate': estimate <= budget, 'estimated_bytes': estimate,
            'budget_bytes': budget, 'context_tokens': context,
            'options': {'num_ctx': context, 'num_thread': min(cpu_threads, 16),
                        'num_gpu': 0, 'num_predict': output_tokens} if estimate <= budget else None,
            'actual_memory_verified': False, 'inference_authorized': False}


def child_probe():
    """Fixed trusted child; resource limits do not isolate files or network."""
    import mmap
    import signal
    report = {}
    resource.setrlimit(resource.RLIMIT_AS, (128*MIB, 128*MIB))
    try:
        with mmap.mmap(-1, 256*MIB):
            report['address_space_denied'] = False
    except OSError as exc:
        report['address_space_denied'] = exc.errno == errno.ENOMEM
    resource.setrlimit(resource.RLIMIT_NOFILE, (32,32))
    opened = []
    try:
        for _ in range(40):
            opened.append(os.open('/dev/null', os.O_RDONLY))
        report['file_descriptors_denied'] = False
    except OSError as exc:
        report['file_descriptors_denied'] = exc.errno == errno.EMFILE
    finally:
        for fd in opened:
            os.close(fd)
    with tempfile.TemporaryFile() as f:
        resource.setrlimit(resource.RLIMIT_FSIZE, (4096,4096))
        signal.signal(signal.SIGXFSZ, signal.SIG_IGN)
        os.write(f.fileno(), b'x'*4096)
        try:
            os.write(f.fileno(), b'x')
            report['file_growth_denied'] = False
        except OSError as exc:
            report['file_growth_denied'] = exc.errno == errno.EFBIG and os.fstat(f.fileno()).st_size == 4096
    return report


def probe():
    result = {'candidate_executed': False, 'sandbox_qualified': False, 'limits': {}}
    try:
        child = subprocess.run([sys.executable, '-I', str(Path(__file__).resolve()), '--child'],
                               capture_output=True, timeout=5, check=True)
        result['limits'] = json.loads(child.stdout)
    except (OSError, ValueError, subprocess.SubprocessError):
        pass
    return result


if __name__ == '__main__':
    print(json.dumps(child_probe() if sys.argv[1:] == ['--child'] else
                     {'hardware': hardware(), 'probe': probe()}, sort_keys=True))
