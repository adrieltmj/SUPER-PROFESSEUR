"""Conservative per-session work quotas for offline science tools."""
from threading import Lock
from .sapiens_neural_bridge import prepare, execute

MIB = 1024**2


def policy(cpus, available_ram):
    if type(cpus) is not int or cpus < 1 or (available_ram is not None and (type(available_ram) is not int or available_ram < 0)):
        raise ValueError('Invalid hardware snapshot')
    if available_ram is None or available_ram < 256*MIB:
        tier, units, calls = 'blocked', 0, 0
    elif available_ram < 1024*MIB or cpus == 1:
        tier, units, calls = 'limited', 20000, 3
    else:
        tier, units, calls = 'standard', 250000, 10
    return dict(tier=tier, work_units=units, max_calls=calls, estimate_only=True,
                remote_authorized=False, training_authorized=False)


def local_policy():
    from .sapiens_resources import detect
    r = detect()
    return policy(r.logical_cpus, r.available_ram)


def estimate(proposal):
    tool, a = proposal['tool'], proposal['arguments']
    if tool == 'polynomial_identity':
        terms = a['left']+a['right']
        degree = max((sum(t['powers']) for t in terms), default=0)
        return max(1, len(terms)) * (degree+1)**a['variables'] * 4
    if tool == 'sequence_discovery':
        return (len(a['training'])+len(a['reserved'])) * (a['max_degree']+1)**2
    if tool == 'oscillator_cycle':
        return len(a['reserved'])*a['steps']*4
    raise ValueError('Unsupported tool')


class ScienceSession:
    """In-process accounting, not a CPU/memory sandbox or authentication layer."""
    def __init__(self, cpus, available_ram):
        p = policy(cpus, available_ram)
        self._remaining = p['work_units']
        self._calls = p['max_calls']
        self._used = set()
        self._lock = Lock()

    def snapshot(self):
        with self._lock:
            return dict(remaining_units=self._remaining, remaining_calls=self._calls,
                        remote_authorized=False, training_authorized=False)

    def run(self, raw, approved_sha256=None):
        p = prepare(raw)
        if approved_sha256 != p['proposal_sha256']:
            raise PermissionError('Matching trusted caller approval required')
        cost = estimate(p['proposal'])
        with self._lock:
            if approved_sha256 in self._used:
                raise PermissionError('Proposal already consumed in session')
            if self._calls < 1 or cost > self._remaining:
                raise PermissionError('Session budget exceeded')
            # Charge before execution; failures cannot restore the allowance.
            self._remaining -= cost
            self._calls -= 1
            self._used.add(approved_sha256)
        return execute(raw, approved_sha256)
