"""Bounded monomial physical-law conjectures; exact SI arithmetic, no model calls."""
from fractions import Fraction
from itertools import product
import hashlib
import json
import re


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(',', ':')).encode()).hexdigest()


def rational(value, positive=False):
    if not isinstance(value, str) or not re.fullmatch(r'-?[0-9]{1,12}(?:/[1-9][0-9]{0,11})?', value):
        raise ValueError('Expected bounded rational string')
    q = Fraction(value)
    if positive and q <= 0:
        raise ValueError('Expected positive value')
    return q


def dimension(value):
    if not isinstance(value, list) or len(value) != 3 or any(type(v) is not int or abs(v) > 8 for v in value):
        raise ValueError('Expected L,M,T exponents')
    return tuple(value)


def monomial(xs, powers):
    out = Fraction(1)
    for x, p in zip(xs, powers):
        out *= x**p
    return out


def discover(inputs, target, training, reserved):
    """Search dimensionless-scale monomials. Training is exact; reserved tolerances
    are caller-supplied absolute SI uncertainty bounds, not statistical tests."""
    if not isinstance(inputs, list) or not 1 <= len(inputs) <= 4:
        raise ValueError('Expected 1–4 input dimensions')
    dims = [dimension(v) for v in inputs]; goal = dimension(target)
    if not isinstance(training, list) or not isinstance(reserved, list) or not 3 <= len(training) or not 2 <= len(reserved) or len(training)+len(reserved) > 32:
        raise ValueError('Invalid sample count')
    def decode(rows, held):
        out=[]; seen=set()
        for row in rows:
            if not isinstance(row, dict) or set(row) != ({'x','y','tolerance'} if held else {'x','y'}):
                raise ValueError('Invalid observation')
            if not isinstance(row['x'], list) or len(row['x']) != len(dims):
                raise ValueError('Invalid inputs')
            x=tuple(rational(v,True) for v in row['x']); y=rational(row['y'],True)
            tolerance=rational(row['tolerance']) if held else Fraction(0)
            if tolerance < 0 or x in seen:
                raise ValueError('Negative tolerance or duplicate input')
            seen.add(x); out.append((x,y,tolerance))
        return out,seen
    fit,seen=decode(training,False); hold,other=decode(reserved,True)
    if seen & other: raise ValueError('Reserved input overlaps training')
    candidates=[]; compatible=0
    for powers in product(range(-2,3),repeat=len(dims)):
        if tuple(sum(p*d[i] for p,d in zip(powers,dims)) for i in range(3)) != goal:
            continue
        compatible+=1
        scale=fit[0][1]/monomial(fit[0][0],powers)
        if all(scale*monomial(x,powers)==y for x,y,_ in fit):
            candidates.append(dict(powers=list(powers),scale=str(scale)))
    result=dict(dimensionally_compatible=compatible,training_candidates=candidates,
                candidate_sha256=digest(candidates),training_sha256=digest(training),reserved_sha256=digest(reserved),
                status='no_candidate' if not candidates else 'ambiguous_training' if len(candidates)>1 else 'pending',
                checks=[],physical_law_verified=False,novelty_verified=False,training_authorized=False)
    if len(candidates)!=1: return result
    c=candidates[0]; scale=Fraction(c['scale'])
    for x,y,tol in hold:
        pred=scale*monomial(x,c['powers']); error=abs(pred-y)
        result['checks'].append(dict(predicted=str(pred),observed=str(y),absolute_error=str(error),tolerance=str(tol),matches=error<=tol))
    result['status']='consistent_with_reserved' if all(r['matches'] for r in result['checks']) else 'contradicted_by_reserved'
    return result
