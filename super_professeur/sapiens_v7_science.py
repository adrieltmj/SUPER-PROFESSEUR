"""Offline evidence audit; never proves a theory or authorizes neural training."""
import hashlib
import json
import re
from fractions import Fraction


def _text(value, field):
    if not isinstance(value, str) or not value.strip() or len(value) > 512:
        raise ValueError(f'invalid {field}')
    return value.strip()


def _number(value):
    if not isinstance(value, str) or not re.fullmatch(r'[+-]?[0-9]{1,48}(?:/[0-9]{1,48}|\.[0-9]{1,24})?', value):
        raise ValueError('invalid exact number')
    try:
        n = Fraction(value)
        if max(len(str(abs(n.numerator))), len(str(n.denominator))) > 48:
            raise ValueError('numeric budget')
        return n
    except ZeroDivisionError as exc:
        raise ValueError('zero denominator') from exc


def _digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False,
                                     separators=(',', ':'), allow_nan=False).encode()).hexdigest()


def protocol(hypothesis, unit, lower, upper, method, minimum_groups=2):
    """A fixed, inclusive prediction interval for one measured quantity."""
    if type(minimum_groups) is not int or not 2 <= minimum_groups <= 32:
        raise ValueError('invalid minimum groups')
    lo, hi = _number(lower), _number(upper)
    if lo > hi:
        raise ValueError('reversed interval')
    p = dict(hypothesis=_text(hypothesis, 'hypothesis'), unit=_text(unit, 'unit'),
             lower=str(lo), upper=str(hi), method=_text(method, 'method'),
             minimum_groups=minimum_groups)
    return {**p, 'protocol_sha256': _digest(p)}


def audit(p, observations):
    """Check declared evidence against the fixed protocol, not external authenticity."""
    if not isinstance(p, dict) or set(p) != {'hypothesis','unit','lower','upper','method','minimum_groups','protocol_sha256'}:
        raise ValueError('invalid protocol schema')
    canonical = protocol(p['hypothesis'], p['unit'], p['lower'], p['upper'], p['method'], p['minimum_groups'])
    if canonical != p:
        raise ValueError('protocol integrity mismatch')
    if not isinstance(observations, list) or len(observations) > 256:
        raise ValueError('invalid observations')
    lo, hi = _number(p['lower']), _number(p['upper'])
    ids, sources, groups, trace = set(), set(), {}, []
    for row in observations:
        if not isinstance(row, dict) or set(row) != {'id','source','group','unit','value','uncertainty','protocol_sha256'}:
            raise ValueError('invalid observation schema')
        oid, src, group = (_text(row[k], k) for k in ('id','source','group'))
        if oid in ids or src in sources:
            raise ValueError('duplicate observation id or source')
        ids.add(oid); sources.add(src)
        if row['protocol_sha256'] != p['protocol_sha256'] or row['unit'] != p['unit']:
            raise ValueError('protocol or unit mismatch')
        value, err = _number(row['value']), _number(row['uncertainty'])
        if err < 0:
            raise ValueError('negative uncertainty')
        a, b = value-err, value+err
        state = ('counterexample_candidate' if b < lo or a > hi else
                 'compatible' if a >= lo and b <= hi else 'inconclusive')
        groups.setdefault(group, set()).add(state)
        trace.append(dict(id=oid, source=src, group=group, interval=[str(a),str(b)], status=state))
    compatible = sum(states == {'compatible'} for states in groups.values())
    if any('counterexample_candidate' in states for states in groups.values()):
        status = 'counterexample_candidate'
    elif any('inconclusive' in states for states in groups.values()):
        status = 'inconclusive'
    elif compatible >= p['minimum_groups']:
        status = 'compatible_declared_replications'
    else:
        status = 'insufficient_evidence'
    return dict(status=status, compatible_declared_groups=compatible, observations=len(trace),
                trace=trace, protocol_sha256=p['protocol_sha256'], evidence_sha256=_digest(observations),
                source_authenticity_verified=False, independence_verified=False,
                preregistration_time_verified=False, hypothesis_proven=False,
                training_performed=False, qualification_performed=False)
