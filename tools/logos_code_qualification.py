"""Paired evaluation summary; no model execution or evidence authentication."""
import math
import re
from collections import Counter

SHA = re.compile(r'[0-9a-f]{64}')
DOMAINS = ('code', 'science')


def wilson(successes, n):
    z = 1.959963984540054
    p = successes / n
    d = 1 + z*z/n
    mid = (p + z*z/(2*n))/d
    half = z*math.sqrt(p*(1-p)/n + z*z/(4*n*n))/d
    return [max(0., mid-half), min(1., mid+half)]


def assess(manifest, baseline, candidate):
    """Score exactly the same predeclared tasks; never authorize promotion.

    Inputs are trusted verifier records, not model-produced claims. A caller
    must authenticate the evaluator and establish dataset independence.
    """
    if not isinstance(manifest, dict) or not 1 <= len(manifest) <= 10000:
        raise ValueError('invalid manifest size')
    if any(not isinstance(k, str) or not k or v not in DOMAINS for k,v in manifest.items()):
        raise ValueError('invalid task manifest')
    def index(rows):
        out = {}
        for row in rows:
            if set(row) != {'task_id', 'passed', 'evidence_sha256'}:
                raise ValueError('invalid result schema')
            k = row['task_id']; h = row['evidence_sha256']
            if k not in manifest or k in out or type(row['passed']) is not bool:
                raise ValueError('invalid or duplicate task')
            if not isinstance(h, str) or not SHA.fullmatch(h):
                raise ValueError('missing evidence digest')
            out[k] = row['passed']
        if set(out) != set(manifest):
            raise ValueError('incomplete evaluation')
        return out
    a,b = index(baseline),index(candidate)
    report = {}
    for domain in DOMAINS:
        keys = [k for k,v in manifest.items() if v == domain]
        n = len(keys)
        if not n:
            raise ValueError('missing evaluation domain')
        c = Counter((a[k],b[k]) for k in keys)
        old = sum(a[k] for k in keys); new = sum(b[k] for k in keys)
        report[domain] = {'n':n,'baseline_pass':old,'candidate_pass':new,
                          'candidate_rate':new/n,'candidate_ci95':wilson(new,n),
                          'improved':c[False,True],'regressed':c[True,False]}
    code,science = report['code'],report['science']
    # Conservative pilot thresholds, not frontier parity criteria.
    gate = (code['n'] >= 100 and science['n'] >= 100 and
            code['candidate_rate'] >= .80 and code['improved'] > code['regressed'] and
            science['regressed'] == 0)
    return {'domains':report,'numeric_pilot_gate':gate,'qualified':False,
            'promoted':False,'scope':'paired supplied records; provenance not authenticated'}
