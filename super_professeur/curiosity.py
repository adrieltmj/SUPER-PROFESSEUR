"""Offline research prioritization; proposals only, no execution or permissions."""
from collections import Counter
from fractions import Fraction
import hashlib
import json

MAX_TOPICS = 100


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(',', ':')).encode()).hexdigest()


def bounded_text(value, limit):
    if not isinstance(value, str) or not value.strip() or len(value) > limit:
        raise ValueError('Invalid text')
    return value.strip()


def integer(value, low, high):
    if type(value) is not int or not low <= value <= high:
        raise ValueError('Invalid bounded integer')
    return value


def prioritize(topics, max_checks=20, limit=5):
    """Rank supplied research proposals with exact rational scores.

    Scores are heuristic, not scientific evidence. Unknown skill is an
    assessment priority, never fabricated as a zero benchmark score.
    """
    integer(max_checks, 1, 100); integer(limit, 1, 20)
    if not isinstance(topics, list) or not 1 <= len(topics) <= MAX_TOPICS:
        raise ValueError('Invalid topic count')
    seen = set(); candidates = []; deferred = []
    fields = {'question','domain','correct','total','educational_value','testability','checks','requires_external','risk'}
    for t in topics:
        if not isinstance(t, dict) or set(t) != fields:
            raise ValueError('Invalid topic schema')
        q = bounded_text(t['question'], 1000); domain = bounded_text(t['domain'], 80)
        key = ' '.join(q.casefold().split())
        if key in seen: raise ValueError('Duplicate question')
        seen.add(key)
        value = integer(t['educational_value'], 0, 5)
        testability = integer(t['testability'], 0, 5)
        checks = integer(t['checks'], 1, 100)
        if type(t['requires_external']) is not bool or t['risk'] not in ('low','review_required'):
            raise ValueError('Invalid constraints')
        correct, total = t['correct'], t['total']
        unknown = correct is None and total is None
        if not unknown:
            integer(total, 1, 100000); integer(correct, 0, total)
        gap = None if unknown else 1-Fraction(correct,total)
        # An unknown skill earns a modest assessment priority, not a measured deficit.
        score = 5*(Fraction(1,2) if unknown else gap)+value+testability-Fraction(checks,20)
        entry = dict(id=digest([q,domain]),question=q,domain=domain,
                     observed_gap=None if unknown else str(gap),score=str(score),checks=checks,
                     next_action='assess_skill' if unknown else 'investigate',
                     estimate_source='caller_supplied_not_authenticated',execution_authorized=False)
        reason = ('review_required' if t['risk']!='low' else 'external_access_required' if t['requires_external'] else 'not_testable' if testability==0 else None)
        if reason: deferred.append(dict(entry,reason=reason))
        else: candidates.append((score,entry))
    selected=[]; remaining=max_checks
    for _,e in sorted(candidates,key=lambda pair:(-pair[0],pair[1]['id'])):
        if len(selected)>=limit or e['checks']>remaining:
            deferred.append(dict(e,reason='proposal_budget_or_limit'))
        else:
            selected.append(e); remaining-=e['checks']
    return dict(selected=selected,deferred=sorted(deferred,key=lambda e:e['id']),
                planned_checks=max_checks-remaining,remaining_checks=remaining,
                deferred_reasons=dict(Counter(e['reason'] for e in deferred)),
                input_sha256=digest(topics),network_authorized=False,training_authorized=False,
                automatic_execution=False,novelty_verified=False)
