"""Corrective candidate generation; never trains or releases data automatically."""
from collections import Counter
import hashlib
from .logos_diagnostic import suite
from .athena_frontier_corpus import Example, normalize, prepare

def corrective_candidates(report, *, new_seed, per_category=4, reviewer):
    if type(new_seed) is not int or new_seed==report.get("seed"):
        raise ValueError("distinct integer seed required")
    if type(per_category) is not int or not 1<=per_category<=6:
        raise ValueError("invalid category quota")
    if not isinstance(reviewer,str) or not reviewer.strip():
        raise ValueError("reviewer identity required")
    seed=report["seed"]
    planned=report["planned"]
    if type(planned) is not int or planned%5 or not 5<=planned<=180:
        raise ValueError("invalid diagnostic size")
    baseline={(d,i):(c,p,e) for d,i,c,p,e in suite(seed,planned//5)}
    seen=set()
    failures=Counter()
    for row in report["rows"]:
        key=(row["domain"],row["id"])
        if key not in baseline or key in seen:
            raise ValueError("invalid or repeated diagnostic item")
        seen.add(key)
        c,p,e=baseline[key]
        if row["category"]!=c or row["expected"]!=str(e) or row["prompt_sha256"]!=hashlib.sha256(p.encode()).hexdigest():
            raise ValueError("diagnostic identity mismatch")
        # Infrastructure failures and empty answers are not evidence of a knowledge gap.
        if row.get("passed") is False and row.get("error_kind")=="incorrect_or_format":
            failures[(key[0],c)]+=1
    heldout={normalize(p) for c,p,e in baseline.values()}
    accepted=set()
    counts=Counter()
    candidates=[]
    for d,i,c,p,e in suite(new_seed,36):
        key=(d,c)
        fp=normalize(p)
        if key not in failures or counts[key]>=per_category or fp in heldout or fp in accepted:
            continue
        accepted.add(fp)
        counts[key]+=1
        candidates.append(Example(p,str(e),d,2,f"{d}-{c}",
            "repository synthetic oracle; corrective seed "+str(new_seed),
            "original",reviewer,"train"))
    # These share reasoning families with the diagnostic. Reserve a separate independent
    # final benchmark with disjoint families; exact deduplication is not semantic isolation.
    result=prepare(candidates,heldout_prompts=[p for c,p,e in baseline.values()])
    return {"error_counts":[{"domain":d,"category":c,"count":n} for (d,c),n in sorted(failures.items())],
            "candidate_counts":[{"domain":d,"category":c,"count":counts[(d,c)]} for d,c in sorted(failures)],
            "corpus":result,"status":"quarantined_pending_review",
            "diagnostic_family_overlap":True,"independent_evaluation_required":True,
            "training_authorized":False}
