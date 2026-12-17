"""Scoped calibration from authenticated observations; no inference or training."""
import hashlib
import hmac
import math
from collections import defaultdict
from logos_code_execution_policy import canonical, require_sha

SKILLS = ('architecture', 'coding', 'debugging', 'testing', 'optimization', 'science')


def signing_message(batch):
    return b'logos-calibration-v1\0' + canonical(batch)


def lower_bound(k, n):
    z = 1.959963984540054
    p = k / n
    return max(0., (p + z*z/(2*n) - z*math.sqrt(p*(1-p)/n + z*z/(4*n*n))) / (1+z*z/n))


def assess(batch, tag, key, model, suite):
    """Trusted evaluator signs a fixed, independently collected batch.

    Confidence must be recorded before scoring. The signature does not prove
    independence or correctness. Recommendations are advisory, not permissions.
    """
    for value in (tag, model, suite):
        require_sha(value)
    if not isinstance(key, bytes) or len(key) < 32:
        raise ValueError('invalid evaluator key')
    if not isinstance(batch, dict) or set(batch) != {'model', 'suite', 'observations'}:
        raise ValueError('invalid batch schema')
    if batch['model'] != model or batch['suite'] != suite:
        raise ValueError('wrong model or suite')
    rows = batch['observations']
    if not isinstance(rows, list) or not 1 <= len(rows) <= 10000:
        raise ValueError('invalid observation count')
    groups, seen = defaultdict(list), set()
    for row in rows:
        if not isinstance(row, dict) or set(row) != {'task', 'skill', 'confidence', 'passed'}:
            raise ValueError('invalid observation schema')
        require_sha(row['task'])
        c = row['confidence']
        if (row['task'] in seen or row['skill'] not in SKILLS or type(row['passed']) is not bool
                or type(c) not in (int, float) or not 0 <= c <= 1):
            raise ValueError('invalid or duplicate observation')
        seen.add(row['task'])
        groups[row['skill']].append((c, int(row['passed'])))
    expected = hmac.new(key, signing_message(batch), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(tag, expected):
        raise ValueError('unauthenticated observations')
    report = {}
    for skill in SKILLS:
        items = groups[skill]
        n = len(items)
        if not n:
            report[skill] = {'n': 0, 'recommendation': 'collect_evidence'}
            continue
        rate = sum(y for c,y in items) / n
        mean = sum(c for c,y in items) / n
        lower = lower_bound(sum(y for c,y in items), n)
        brier = sum((c-y)**2 for c,y in items) / n
        if n < 30:
            action = 'collect_evidence'
        elif lower < .80 or mean-rate > .10 or brier > .15:
            action = 'prioritize_external_verification'
        else:
            action = 'continue_with_verification'
        report[skill] = {'n': n, 'pass_rate': rate, 'mean_confidence': mean,
                         'confidence_gap': mean-rate, 'brier': brier,
                         'wilson_lower_95': lower, 'recommendation': action}
    return {'model': model, 'suite': suite, 'skills': report,
            'qualified': False, 'training_authorized': False}
