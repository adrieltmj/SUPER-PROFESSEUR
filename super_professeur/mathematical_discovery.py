"""Bounded exact polynomial conjecture discovery, not a proof of an unknown law."""
from fractions import Fraction
import hashlib
import json
import re

MAX_DEGREE = 8
MAX_SAMPLES = 64


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(',', ':')).encode()).hexdigest()


def rational(value):
    if not isinstance(value, str) or not re.fullmatch(r'-?[0-9]{1,30}(?:/[1-9][0-9]{0,29})?', value):
        raise ValueError('Expected bounded rational string')
    return Fraction(value)


def evaluate(coefficients, n):
    """Newton basis: sum c[j] * binomial(n,j), for integer n >= 0."""
    if type(n) is not int or not 0 <= n <= 1000000:
        raise ValueError('Index outside bounds')
    term = Fraction(1); result = Fraction(0)
    for j, c in enumerate(coefficients):
        if j:
            term = term * (n-j+1) / j
        result += c * term
    return result


def discover(training, reserved, max_degree=MAX_DEGREE):
    """Fit only the training prefix; test a single frozen candidate on reserved data."""
    if type(max_degree) is not int or not 0 <= max_degree <= MAX_DEGREE:
        raise ValueError('Invalid degree bound')
    if not isinstance(training, list) or not isinstance(reserved, list) or len(training) < 4 or len(reserved) < 2 or len(training)+len(reserved)>MAX_SAMPLES:
        raise ValueError('Invalid sample count')
    train = [rational(v) for v in training]
    held = [rational(v) for v in reserved]
    row = train[:]; coefficients = []
    # Require at least one redundant training point beyond interpolation.
    for degree in range(min(max_degree, len(train)-2)+1):
        coefficients.append(row[0])
        if all(v == row[0] for v in row):
            break
        row = [b-a for a,b in zip(row,row[1:])]
    else:
        return dict(status='no_candidate', training_sha256=digest(training),
                    reserved_sha256=digest(reserved), universal_proof=False,
                    novelty_verified=False, training_authorized=False)
    if any(evaluate(coefficients,i)!=v for i,v in enumerate(train)):
        raise ArithmeticError('Training reconstruction failed')
    candidate = dict(basis='binomial', coefficients=[str(c) for c in coefficients],
                     degree=len(coefficients)-1, domain='nonnegative integers')
    commitment = digest(candidate)
    checks = []
    for i, actual in enumerate(held, start=len(train)):
        predicted = evaluate(coefficients,i)
        checks.append(dict(index=i, predicted=str(predicted), observed=str(actual), matches=predicted==actual))
    return dict(status='consistent_with_reserved_samples' if all(r['matches'] for r in checks) else 'counterexample_found',
                candidate=candidate, candidate_sha256=commitment, training_sha256=digest(training),
                reserved_sha256=digest(reserved), checks=checks,
                counterexamples=[r for r in checks if not r['matches']],
                universal_proof=False, novelty_verified=False, training_authorized=False)
