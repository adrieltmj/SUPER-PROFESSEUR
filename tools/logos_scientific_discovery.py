"""Bounded dimensional monomial search on supplied rational SI observations."""
from fractions import Fraction
from itertools import product


def rational(x):
    if type(x) not in (int, str) or len(str(x)) > 48:
        raise ValueError('bounded rational required')
    q = Fraction(x)
    if abs(q.numerator) > 10**9 or q.denominator > 10**9:
        raise ValueError('rational bound')
    return q


def dimension(d):
    if not isinstance(d, (tuple, list)) or len(d) != 7 or any(type(x) is not int or abs(x) > 12 for x in d):
        raise ValueError('seven bounded SI exponents required')
    return tuple(d)


def discover(inputs, output, training, holdout):
    """Search y=c*product(x**p), p in [-2,2], c dimensionless.

    Dimensions ordered L,M,T,I,temperature,amount,luminous intensity.
    Values must already be in coherent SI units; strictly positive inputs.
    Holdout is coordinate-disjoint, not proven independently collected.
    """
    if not isinstance(inputs, (list, tuple)) or not 1 <= len(inputs) <= 4:
        raise ValueError('one to four inputs required')
    dims = [dimension(d) for d in inputs]
    target = dimension(output)
    n = len(dims)

    def parse(rows, minimum):
        if not isinstance(rows, list) or not minimum <= len(rows) <= 128:
            raise ValueError('invalid observation count')
        result = {}
        for row in rows:
            if not isinstance(row, dict) or set(row) != {'x', 'y', 'tolerance'} or not isinstance(row['x'], list) or len(row['x']) != n:
                raise ValueError('invalid observation')
            x = tuple(map(rational, row['x']))
            y, tol = rational(row['y']), rational(row['tolerance'])
            if any(v <= 0 for v in x) or tol < 0 or x in result:
                raise ValueError('nonpositive input, negative tolerance or duplicate coordinate')
            result[x] = (y, tol)
        return result

    train, test = parse(training, 3), parse(holdout, 2)
    if train.keys() & test.keys():
        raise ValueError('overlapping training and holdout')
    if any(tol != 0 for _, tol in train.values()):
        raise ValueError('exact training observations required')

    def basis(x, powers):
        result = Fraction(1)
        for value, power in zip(x, powers):
            result *= value ** power
        return result

    fitted = []
    first = min(train)
    for powers in product(range(-2, 3), repeat=n):
        if tuple(sum(p*d[j] for p, d in zip(powers, dims)) for j in range(7)) != target:
            continue
        c = train[first][0] / basis(first, powers)
        if all(c*basis(x, powers) == y for x, (y, _) in train.items()):
            fitted.append((powers, c))
    # Freeze all fits before looking at holdout; never pick a winner on holdout.
    results = []
    for powers, c in fitted:
        counterexample = None
        passed = 0
        for x, (y, tol) in sorted(test.items()):
            predicted = c*basis(x, powers)
            if abs(predicted-y) <= tol:
                passed += 1
            elif counterexample is None:
                counterexample = {'x': list(map(str, x)), 'observed': str(y),
                                  'predicted': str(predicted), 'tolerance': str(tol)}
        results.append({'powers': list(powers), 'coefficient': str(c), 'holdout_passed': passed,
                        'holdout_total': len(test), 'counterexample': counterexample})
    return {'candidates': results, 'searched': 5**n, 'ambiguous_training_fit': len(fitted)>1,
            'status': 'no_fit' if not fitted else 'review_required', 'novelty_proven': False,
            'measurement_provenance_verified': False, 'teaching_as_fact_authorized': False}
