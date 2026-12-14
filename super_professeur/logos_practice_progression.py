"""Conservative difficulty recommendation from a single local practice batch.

The client declares whether the submitted first attempt was assisted.
This is a formative heuristic, not an authenticated mastery measurement.
No persistent learner state or model training.
"""
from .logos_omega_foundation import parse
from .logos_omega_data import recompute
from .logos_learner_feedback import feedback


def recommend(attempts, bank):
    if type(attempts) is not list or not 1 <= len(attempts) <= 3:
        raise ValueError("Expected one to three first attempts")
    seen = set()
    identity = None
    correct = wrong = assisted = invalid = 0
    focus = {}
    for attempt in attempts:
        if type(attempt) is not dict or set(attempt) != {"lesson_id", "answer", "assisted"}:
            raise ValueError("Invalid attempt")
        ident, answer, helped = attempt["lesson_id"], attempt["answer"], attempt["assisted"]
        if type(ident) is not str or ident in seen or ident not in bank:
            raise ValueError("Unknown or duplicate practice lesson")
        if type(answer) is not str or not 1 <= len(answer) <= 4096 or type(helped) is not bool:
            raise ValueError("Invalid attempt values")
        seen.add(ident)
        row = bank[ident]
        scope = (row["topic"], row["language"], row["level"])
        if identity is None:
            identity = scope
        elif identity != scope:
            raise ValueError("Mixed skill, language or difficulty")
        if helped:
            assisted += 1
            continue
        target = parse(recompute(row), row["topic"])
        if target is None:
            raise ValueError("Invalid reference")
        actual = parse(answer, row["topic"])
        if actual is None:
            invalid += 1
        elif actual == target:
            correct += 1
        else:
            wrong += 1
            detail = feedback(row, answer)
            kind = detail['kind']
            if kind not in ('unknown', 'ambiguous', 'format', 'correct'):
                entry = focus.setdefault(kind, {'kind': kind, 'hint': detail['hint'], 'matches': 0})
                entry['matches'] += 1
    domain, language, level = identity
    if correct + wrong < 3:
        next_level, reason = level, "insufficient_evidence"
    elif correct == 3:
        next_level, reason = min(3, level + 1), "challenge" if level < 3 else "maintain"
    elif wrong >= 2:
        next_level, reason = max(1, level - 1), "consolidate" if level > 1 else "maintain"
    else:
        next_level, reason = level, "maintain"
    # A conservative, fixed formative schedule, not a learned forgetting curve.
    # Three independent-looking correct answers permit a longer first interval.
    # Incomplete evidence never lengthens the interval.
    if correct == 3:
        review_basis, offsets = "three_correct", [3, 7, 14]
    elif wrong:
        review_basis, offsets = "observed_error", [1, 3, 7]
    else:
        review_basis, offsets = "limited_evidence", [1, 3, 7]
    return {"domain": domain, "language": language, "level": level,
            "recommended_level": next_level, "reason": reason,
            "observations": {"correct": correct, "wrong": wrong, "assisted": assisted, "invalid": invalid},
            "review_focus": sorted(focus.values(), key=lambda x: (-x["matches"], x["kind"])),
            "review_plan": {"basis": review_basis, "day_offsets": offsets,
                            "level": level, "examples_per_review": 3,
                            "prefer_unseen_problems": True,
                            "retention_measured": False, "reminders_scheduled": False},
            "reasoning_inferred": False,
            "mastery_certified": False, "first_attempt_independently_verified": False,
            "external_validation": False, "training_performed": False}


def compare_autonomy(before, after, bank):
    """Compare two fresh batches at the same difficulty, not long-term mastery.

    First-attempt and assistance declarations remain unauthenticated.
    """
    initial, followup = recommend(before, bank), recommend(after, bank)
    scope = ("domain", "language", "level")
    if any(initial[k] != followup[k] for k in scope):
        raise ValueError("Comparison requires matching practice scope")
    keys = [bank[a["lesson_id"]]["canonical_problem_id"] for a in before + after]
    if len(set(keys)) != len(keys):
        raise ValueError("Comparison requires distinct mathematical problems")
    b, a = initial["observations"], followup["observations"]
    comparable = b["correct"] + b["wrong"] == a["correct"] + a["wrong"] == 3
    change = a["correct"] - b["correct"] if comparable else None
    return {**{k: initial[k] for k in scope},
            "before": b, "after": a, "comparable": comparable,
            "change_correct": change, "scope": "descriptive practice comparison",
            "mastery_certified": False, "retention_measured": False,
            "causal_improvement_established": False,
            "first_attempt_independently_verified": False,
            "external_validation": False}
