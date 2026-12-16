"""Bounded exact polynomial identities over Q; no model or external execution."""
from fractions import Fraction
from itertools import product
from math import comb
import re

MAX_DEGREE = 8
MAX_VARIABLES = 3


def parse(terms, variables):
    if type(variables) is not int or not 1 <= variables <= MAX_VARIABLES:
        raise ValueError('Invalid variable count')
    if not isinstance(terms, list) or len(terms) > 165:
        raise ValueError('Invalid term list')
    out = {}
    for term in terms:
        if not isinstance(term, dict) or set(term) != {'powers', 'coefficient'}:
            raise ValueError('Invalid term')
        p, c = term['powers'], term['coefficient']
        if not isinstance(p, list) or len(p) != variables or any(type(i) is not int or not 0 <= i <= MAX_DEGREE for i in p) or sum(p) > MAX_DEGREE:
            raise ValueError('Invalid powers')
        if not isinstance(c, str) or not re.fullmatch(r'-?[0-9]{1,30}(?:/[1-9][0-9]{0,29})?', c):
            raise ValueError('Invalid rational coefficient')
        k = tuple(p); out[k] = out.get(k, Fraction(0)) + Fraction(c)
    return {k: v for k, v in out.items() if v}


def serialize(poly):
    return [{'powers': list(k), 'coefficient': str(v)} for k, v in sorted(poly.items()) if v]


def multiply(a, b):
    out = {}
    for p, c in a.items():
        for q, d in b.items():
            k = tuple(i+j for i,j in zip(p,q))
            if sum(k) > MAX_DEGREE:
                raise ValueError('Degree limit exceeded')
            out[k] = out.get(k, Fraction(0)) + c*d
    return {k: v for k, v in out.items() if v}


def evaluate(poly, point):
    result = Fraction(0)
    for powers, coefficient in poly.items():
        term = coefficient
        for x, p in zip(point, powers):
            term *= x**p
        result += term
    return result


def verify_identity(left, right, variables):
    """Coefficient equality proves polynomial equality on Q^variables (also R)."""
    a, b = parse(left, variables), parse(right, variables)
    diff = {k: a.get(k,0)-b.get(k,0) for k in a.keys() | b.keys()}
    diff = {k:v for k,v in diff.items() if v}
    result = dict(status='proved' if not diff else 'refuted', residual=serialize(diff),
                  proof_method='exact_coefficient_comparison', domain='rational and real tuples',
                  counterexample=None, novelty_verified=False, independent_review=False,
                  training_authorized=False)
    if diff:
        # Nonzero degree-d polynomial cannot vanish on a Cartesian grid of d+1 values per variable.
        d = max(sum(k) for k in diff)
        for point in product(range(d+1), repeat=variables):
            x,y = evaluate(a,point),evaluate(b,point)
            if x != y:
                result['counterexample'] = dict(point=list(point),left=str(x),right=str(y))
                return result
        raise ArithmeticError('Nonzero residual without grid witness')
    return result


def discover_binomial(degree):
    """Generate the binomial expansion by repeated multiplication and verify
    against the independently computed combinatorial coefficients."""
    if type(degree) is not int or not 0 <= degree <= MAX_DEGREE:
        raise ValueError('Invalid degree')
    p={(0,0):Fraction(1)}; base={(1,0):Fraction(1),(0,1):Fraction(1)}
    for _ in range(degree):
        p=multiply(p,base)
    expected={(degree-k,k):Fraction(comb(degree,k)) for k in range(degree+1)}
    result=verify_identity(serialize(p),serialize(expected),2)
    return dict(degree=degree, expansion=serialize(p), verification=result,
                discovery_scope='rediscovery of known binomial identity')
