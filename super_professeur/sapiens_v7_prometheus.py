"""Bounded multi-condition scientific audit; no inference or discovery certification."""
import re
from .sapiens_v7_science import _digest, _number, _text

KEY = re.compile(r'[a-z][a-z0-9_-]{0,39}')
SHA = re.compile(r'[0-9a-f]{64}')


def _key(value):
    if type(value) is not str or not KEY.fullmatch(value):
        raise ValueError('invalid identifier')
    return value


def _sha(value):
    if type(value) is not str or not SHA.fullmatch(value):
        raise ValueError('invalid commitment')
    return value


def protocol(hypothesis, method, conditions, minimum_groups=2):
    """Commit explicit prediction intervals before the caller gathers evidence."""
    if type(minimum_groups) is not int or not 2 <= minimum_groups <= 32:
        raise ValueError('invalid replication requirement')
    if type(conditions) is not list or not 2 <= len(conditions) <= 8:
        raise ValueError('invalid condition count')
    seen = set()
    clean = []
    for row in conditions:
        if type(row) is not dict or set(row) != {'id','unit','lower','upper'}:
            raise ValueError('invalid condition')
        ident = _key(row['id'])
        lo, hi = _number(row['lower']), _number(row['upper'])
        if ident in seen or lo > hi:
            raise ValueError('duplicate condition or reversed interval')
        seen.add(ident)
        clean.append(dict(id=ident, unit=_text(row['unit'],'unit'), lower=str(lo), upper=str(hi)))
    body = dict(hypothesis=_text(hypothesis,'hypothesis'), method=_text(method,'method'),
                conditions=clean, minimum_groups=minimum_groups)
    return dict(body, protocol_sha256=_digest(body))


def audit(p, observations, *, protocol_sha256, evidence_sha256):
    """Check fixed evidence against separately supplied commitments.

    One observation per declared group and condition. Source digests must be
    unique across the audit. Neither provenance nor group independence is proven.
    """
    _sha(protocol_sha256); _sha(evidence_sha256)
    if type(p) is not dict or set(p) != {'hypothesis','method','conditions','minimum_groups','protocol_sha256'}:
        raise ValueError('invalid protocol')
    canonical = protocol(p['hypothesis'],p['method'],p['conditions'],p['minimum_groups'])
    if p != canonical or p['protocol_sha256'] != protocol_sha256:
        raise ValueError('protocol commitment mismatch')
    if type(observations) is not list or len(observations) > 256:
        raise ValueError('invalid observation count')
    conditions = {r['id']:r for r in p['conditions']}
    ids, sources, groups, trace = set(), set(), {}, []
    for row in observations:
        if type(row) is not dict or set(row) != {'id','group','condition','unit','value','uncertainty','source_sha256','protocol_sha256'}:
            raise ValueError('invalid observation schema')
        ident, group, condition = (_key(row[k]) for k in ('id','group','condition'))
        source = _sha(row['source_sha256'])
        if ident in ids or source in sources or condition in groups.get(group,{}):
            raise ValueError('duplicate observation, source or group-condition')
        if condition not in conditions or row['protocol_sha256'] != protocol_sha256:
            raise ValueError('unknown condition or protocol mismatch')
        spec = conditions[condition]
        if row['unit'] != spec['unit']:
            raise ValueError('unit mismatch')
        value, err = _number(row['value']), _number(row['uncertainty'])
        if err < 0:
            raise ValueError('negative uncertainty')
        a,b = value-err,value+err
        lo,hi = _number(spec['lower']),_number(spec['upper'])
        state = ('counterexample_candidate' if b < lo or a > hi else
                 'compatible' if lo <= a <= b <= hi else 'inconclusive')
        ids.add(ident); sources.add(source)
        groups.setdefault(group,{})[condition] = state
        trace.append(dict(id=ident,group=group,condition=condition,source_sha256=source,
                          interval=[str(a),str(b)],status=state))
    if _digest(observations) != evidence_sha256:
        raise ValueError('evidence commitment mismatch')
    complete = [g for g, states in groups.items() if set(states) == set(conditions)]
    compatible = sorted(g for g in complete if set(groups[g].values()) == {'compatible'})
    missing = {g:sorted(set(conditions)-set(states)) for g,states in groups.items() if g not in complete}
    if any(r['status']=='counterexample_candidate' for r in trace):
        status = 'counterexample_candidate'
    elif any(r['status']=='inconclusive' for r in trace):
        status = 'inconclusive'
    elif len(compatible) >= p['minimum_groups'] and not missing:
        status = 'compatible_declared_replications'
    else:
        status = 'insufficient_evidence'
    return dict(status=status, protocol_sha256=protocol_sha256, evidence_sha256=evidence_sha256,
                trace=trace, complete_groups=sorted(complete), compatible_groups=compatible,
                missing_conditions=missing, source_authenticity_verified=False,
                independence_verified=False, preregistration_time_verified=False,
                hypothesis_proven=False, original_discovery=False, eligible_for_teaching_as_fact=False,
                training_performed=False, qualification_performed=False, model_calls=0)
