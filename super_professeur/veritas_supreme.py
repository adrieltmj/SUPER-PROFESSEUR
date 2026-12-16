"""Second-method audit of bounded polynomial identities, not external peer review."""
from fractions import Fraction
from itertools import product
from math import lcm, prod
import hashlib
import json
import re


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()).hexdigest()


def decode(terms, variables):
    if not isinstance(terms, list) or len(terms) > 165:
        raise ValueError('Invalid terms')
    out = []
    for term in terms:
        if not isinstance(term, dict) or set(term) != {'powers','coefficient'}:
            raise ValueError('Invalid term schema')
        p, c = term['powers'], term['coefficient']
        if not isinstance(p, list) or len(p) != variables or any(type(i) is not int or not 0 <= i <= 8 for i in p) or sum(p)>8:
            raise ValueError('Invalid exponents')
        if not isinstance(c, str) or not re.fullmatch(r'-?[0-9]{1,30}(?:/[1-9][0-9]{0,29})?', c):
            raise ValueError('Invalid coefficient')
        out.append((tuple(p), Fraction(c)))
    return out


def audit_identity(left, right, variables, claim):
    """Verify claimed status and witness using exact grid values, not normalization.

    A polynomial of total degree d vanishing on a (d+1)^variables Cartesian
    grid is identically zero (root bound and induction on variables).
    No other fields of the originating report are certified.
    """
    if type(variables) is not int or not 1 <= variables <= 3:
        raise ValueError('Invalid variable count')
    if not isinstance(claim, dict) or set(claim) != {'status','counterexample'} or claim['status'] not in ('proved','refuted'):
        raise ValueError('Invalid claim schema')
    a,b = decode(left,variables),decode(right,variables)
    d=max((sum(p) for p,c in a+b),default=0)
    denominator=lcm(*(c.denominator for p,c in a+b))
    if denominator.bit_length() > 4096:
        raise ValueError('Combined denominator exceeds resource bound')
    def scaled(terms):
        return [(p,c.numerator*(denominator//c.denominator)) for p,c in terms]
    aa,bb=scaled(a),scaled(b)
    def at(terms,point):
        return sum(c*prod(x**p for x,p in zip(point,powers)) for powers,c in terms)
    witness=None; checked=0
    for point in product(range(d+1),repeat=variables):
        checked+=1
        x,y=at(aa,point),at(bb,point)
        if x!=y:
            witness=dict(point=list(point),left=str(Fraction(x,denominator)),right=str(Fraction(y,denominator)))
            break
    actual='refuted' if witness is not None else 'proved'
    claimed_witness=claim['counterexample']
    witness_ok=claimed_witness is None if actual=='proved' else False
    if actual=='refuted' and isinstance(claimed_witness,dict) and set(claimed_witness)=={'point','left','right'}:
        p=claimed_witness['point']
        if isinstance(p,list) and len(p)==variables and all(type(x) is int and 0<=x<=8 for x in p):
            x,y=at(aa,p),at(bb,p)
            witness_ok=x!=y and claimed_witness['left']==str(Fraction(x,denominator)) and claimed_witness['right']==str(Fraction(y,denominator))
    report=dict(protocol='veritas-grid-v1',input_sha256=digest([left,right,variables]),claim_sha256=digest(claim),
                actual_status=actual,checks=checked,grid_size=(d+1)**variables,counterexample=witness,
                claim_verified=claim['status']==actual and witness_ok,certified_fields=['status','counterexample'],
                independent_algorithm=True,external_review=False,novelty_verified=False,teaching_as_fact=False,training_authorized=False)
    return dict(report,report_sha256=digest(report))
