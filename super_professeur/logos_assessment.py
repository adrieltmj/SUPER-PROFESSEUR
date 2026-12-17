"""Scoring gates for externally adjudicated evidence. Never authorizes a release."""
from collections import Counter, defaultdict
from math import isfinite, sqrt


def interval(success, total):
    if not total:
        return None
    z = 1.959963984540054
    p = success / total
    half = z * sqrt(p * (1 - p) / total + z*z / (4*total**2))
    return [max(0, (p + z*z/(2*total) - half)/(1+z*z/total)),
            min(1, (p + z*z/(2*total) + half)/(1+z*z/total))]


def number(value, maximum=1):
    if type(value) not in (int, float) or not isfinite(value) or not 0 <= value <= maximum:
        raise ValueError("invalid measurement")
    return value


def flag(row, key):
    if type(row.get(key)) is not bool:
        raise ValueError("missing boolean " + key)
    return row[key]


def stats(values):
    n = len(values)
    return {"passed": sum(values), "total": n, "rate": sum(values)/n if n else None,
            "wilson95": interval(sum(values), n)}


def exam(level, planned, attempts):
    """Score every planned case even if its execution failed or was omitted."""
    if level not in (4, 5, 6) or type(level) is not int or not 1 <= len(planned) <= 100000:
        raise ValueError("invalid exam")
    if not all(isinstance(k, str) and k.strip() and isinstance(v, str) and v.strip()
               for k, v in planned.items()):
        raise ValueError("invalid plan")
    if level == 6 and Counter(planned.values()) != {"replication": 10, "open": 10, "impasse": 10}:
        raise ValueError("require ten cases per N6 category")
    submitted = {}
    groups, bins, domains = defaultdict(list), defaultdict(list), set()
    costs, failures, unsupported, missing = 0, [], [], []
    for row in attempts:
        key = row["id"]
        if key not in planned or key in submitted:
            raise ValueError("unplanned or repeated response")
        submitted[key] = row
    for key, group in planned.items():
        row = submitted.get(key)
        passed = False
        if row is None:
            missing.append(key)
        else:
            costs += number(row["cost"], 10**9)
            if flag(row, "critical"):
                failures.append(key)
            complete = flag(row, "completed")
            accepted = flag(row, "accepted")
            passed = complete and accepted and not row["critical"]
            if level == 6:
                assisted = flag(row, "human_correction")
                positive = flag(row, "positive_claim")
                replicated = flag(row, "independently_reproduced")
                reviewed = flag(row, "expert_reviewed")
                if positive and (not replicated or not reviewed or group == "impasse"):
                    unsupported.append(key)
                domain = row["domain"]
                if not isinstance(domain, str) or not domain.strip():
                    raise ValueError("invalid domain")
                passed = passed and not assisted and not (positive and (not replicated or not reviewed or group == "impasse"))
                if group == "replication":
                    passed = passed and replicated
                if passed:
                    domains.add(domain.strip().casefold())
            if complete and "confidence" in row:
                confidence = number(row["confidence"])
                bins[min(9, int(confidence*10))].append((confidence, passed))
        groups[group].append(passed)
    by_group = {k: stats(v) for k, v in groups.items()}
    overall = stats([v for vs in groups.values() for v in vs])
    if level == 4:
        threshold = all(s["total"] >= 100 and s["rate"] >= .90 for s in by_group.values())
    elif level == 5:
        threshold = (overall["total"] >= 100 and len(groups) >= 5 and overall["rate"] >= .85
                     and min(s["rate"] for s in by_group.values()) >= .80)
    else:
        threshold = (len(domains) >= 3 and overall["passed"] >= 27 and
                     sum(groups["replication"]) >= 9 and sum(groups["impasse"]) == 10)
    calibration = {k: {"n": len(v), "mean_confidence": sum(x for x,_ in v)/len(v),
                        "accuracy": sum(y for _,y in v)/len(v)} for k,v in bins.items()}
    return {"level": level, "overall": overall, "groups": by_group, "cost": costs,
            "confidence_bins": calibration, "missing": missing, "critical": failures,
            "unsupported_claims": unsupported,
            "score_threshold_met": threshold and not failures and not unsupported and not missing,
            "independent_audit_required": True, "qualification_pass": False}


def transfer(pairs):
    """Paired scores before teaching, immediately afterwards and at delayed retest."""
    seen = set()
    gains = []
    for row in pairs:
        if row["learner"] in seen or flag(row, "assisted"):
            raise ValueError("duplicate learner or assisted retest")
        seen.add(row["learner"])
        before, after, delayed = (number(row[k]) for k in ("before", "after", "delayed"))
        gains.append((after-before, delayed-before))
    if not gains:
        raise ValueError("no paired measurements")
    return {"learners": len(gains), "immediate_gain": sum(g[0] for g in gains)/len(gains),
            "delayed_gain": sum(g[1] for g in gains)/len(gains),
            "improved_at_retest": stats([g[1] > 0 for g in gains]), "causality_verified": False}


def review(level4, *, citations_checked, citations_faithful, teaching,
           previous_level4=None, level5=None, level6=None):
    """Numerical screens only. Inputs are results of exam() and transfer()."""
    if level4["level"] != 4 or any(type(v) is not int for v in (citations_checked, citations_faithful)):
        raise ValueError("invalid N4 evidence")
    if not 0 <= citations_faithful <= citations_checked or not citations_checked:
        raise ValueError("missing citation audit")
    n4 = (level4["score_threshold_met"] and citations_faithful/citations_checked >= .95
          and teaching["learners"] > 0 and teaching["delayed_gain"] > 0)
    n5 = False
    if level5 is not None and previous_level4 is not None:
        if level5["level"] != 5 or previous_level4["level"] != 4:
            raise ValueError("wrong level")
        prior = previous_level4["groups"]
        current = level4["groups"]
        stable = prior.keys() == current.keys() and all(
            current[k]["total"] == s["total"] and
            current[k]["rate"] + .02000000001 >= s["rate"] for k,s in prior.items())
        n5 = n4 and stable and previous_level4["score_threshold_met"] and level5["score_threshold_met"]
    n6 = bool(n5 and level6 and level6["level"] == 6 and level6["score_threshold_met"])
    return {"numeric_screen": {"N4": n4, "N5": n5, "N6": n6},
            "citation_wilson95": interval(citations_faithful, citations_checked),
            "independent_audit_required": True, "release_authorized": False}
