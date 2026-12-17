"""Bounded hypothesis discrimination from authenticated observations; no execution."""
import hashlib
import hmac
from fractions import Fraction
from logos_code_execution_policy import canonical, sha, require_sha


def signing_message(plan, observations):
    return b'logos-reasoning-v1\0' + canonical([sha(plan), observations])


def assess(plan, observations, tag, key, *, budget):
    """Select the next discriminating check; predictions are assumptions, not facts.

    Operator supplies a fixed plan, trusted verifier and abstract integer budget.
    The verifier must actually perform the checks and protect its signing key.
    """
    if type(budget) is not int or not 1 <= budget <= 100000:
        raise ValueError('invalid budget')
    if not isinstance(key, bytes) or len(key) < 32:
        raise ValueError('invalid key')
    require_sha(tag)
    if not isinstance(plan, dict) or set(plan) != {'problem', 'hypotheses', 'checks'}:
        raise ValueError('invalid plan')
    require_sha(plan['problem'])
    hypotheses = plan['hypotheses']
    if (not isinstance(hypotheses, list) or not 2 <= len(hypotheses) <= 16
            or any(not isinstance(x, str) or not x.strip() or len(x) > 64 for x in hypotheses)
            or len(set(hypotheses)) != len(hypotheses)):
        raise ValueError('invalid hypotheses')
    checks = plan['checks']
    if not isinstance(checks, list) or not 1 <= len(checks) <= 64:
        raise ValueError('invalid checks')
    by_id = {}
    for check in checks:
        if not isinstance(check, dict) or set(check) != {'id', 'cost', 'depends', 'predictions'}:
            raise ValueError('invalid check schema')
        ident, cost, deps, pred = (check[k] for k in ('id', 'cost', 'depends', 'predictions'))
        if (not isinstance(ident, str) or not ident.strip() or len(ident) > 64 or ident in by_id
                or type(cost) is not int or not 1 <= cost <= 100000):
            raise ValueError('invalid check identity or cost')
        if (not isinstance(deps, list) or any(not isinstance(d, str) or d not in by_id for d in deps)
                or len(set(deps)) != len(deps)):
            raise ValueError('invalid or forward dependency')
        if (not isinstance(pred, dict) or set(pred) != set(hypotheses)
                or any(type(v) is not bool for v in pred.values())):
            raise ValueError('invalid predictions')
        by_id[ident] = check
    if not isinstance(observations, list) or len(observations) > len(checks):
        raise ValueError('invalid observations')
    seen, conclusive, remaining, spent = set(), set(), set(hypotheses), 0
    for obs in observations:
        if not isinstance(obs, dict) or set(obs) != {'id', 'outcome', 'evidence'}:
            raise ValueError('invalid observation schema')
        ident, outcome = obs['id'], obs['outcome']
        require_sha(obs['evidence'])
        if (not isinstance(ident, str) or ident not in by_id or ident in seen
                or (outcome is not None and type(outcome) is not bool)):
            raise ValueError('invalid or duplicate observation')
        check = by_id[ident]
        if not set(check['depends']) <= conclusive:
            raise ValueError('missing conclusive prerequisite')
        seen.add(ident)
        spent += check['cost']
        if outcome is not None:
            conclusive.add(ident)
            remaining = {h for h in remaining if check['predictions'][h] == outcome}
    expected = hmac.new(key, signing_message(plan, observations), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(tag, expected):
        raise ValueError('unauthenticated observations')
    if spent > budget:
        raise ValueError('observations exceed budget')
    available = budget - spent
    # Value of a direct check = count of hypothesis pairs it could distinguish.
    # Include prerequisites by searching dependency closures of affordable checks.
    options = []
    if len(remaining) > 1:
        for ident, check in by_id.items():
            if ident in seen:
                continue
            yes = sum(check['predictions'][h] for h in remaining)
            pairs = yes * (len(remaining) - yes)
            if not pairs:
                continue
            closure, stack = {ident}, list(check['depends'])
            blocked = False
            while stack:
                dep = stack.pop()
                if dep in conclusive or dep in closure:
                    continue
                if dep in seen:
                    blocked = True
                    break
                closure.add(dep)
                stack.extend(by_id[dep]['depends'])
            cost = sum(by_id[c]['cost'] for c in closure)
            if blocked or cost > available:
                continue
            first = next(c for c in by_id if c in closure and set(by_id[c]['depends']) <= conclusive)
            options.append((Fraction(pairs, cost), pairs, cost, ident, first))
    options.sort(key=lambda x: (-x[0], -x[1], x[2], x[3], x[4]))
    selected = options[0] if options else None
    status = ('all_hypotheses_rejected' if not remaining else
              'one_consistent_hypothesis' if len(remaining) == 1 else
              'check_recommended' if selected else 'underdetermined')
    return {'status': status, 'remaining': sorted(remaining), 'spent': spent,
            'budget_remaining': available, 'next_check': selected[4] if selected else None,
            'target_check': selected[3] if selected else None,
            'planned_cost': selected[2] if selected else None,
            'hypothesis_proven': False, 'execution_authorized': False}
