"""V7 stage 10: offline candidate selection and qualification gates.
No training, inference, automatic promotion or claim of independent review.
"""
import json
from collections import Counter,defaultdict
from pathlib import Path
from .sapiens_curriculum import digest
from .sapiens_independent import read,validate_hash
from .sapiens_v4_selection import grade,validate_suite,STRATA
from .sapiens_v4_balanced import normalize
from .sapiens_v5_audit import evidence
from .sapiens_v5_qualification import compare_final,verified_members,REFERENCE_SHA
from .sapiens_v4_qualification import compare_historical
from .sapiens_v6_retention import probes,method_scores
from .sapiens_v7_corpus import exclusions,generate
from .sapiens_v7_exploration import plan,POLICIES
from .sapiens_v7_result import verify

EVALUATION_ENABLED=False

def selected_cases(checkpoint):
    rows=evidence()["development"];methods=probes();adapter=checkpoint["decision"]["adapter_sha256"]
    d,_=grade(rows,checkpoint["development"],adapter,digest(rows))
    m,_=method_scores(methods,checkpoint["methods"],adapter)
    return {("development",k) for k,v in d.items() if v}|{("methods",k) for k,v in m.items() if v}

def choose(initial,baseline,candidates):
    """Predeclared set dominance, no held-out scores in selection."""
    validate_hash(initial)
    if set(candidates)!=set(POLICIES):raise ValueError("Both policies required")
    for c in candidates.values():
        validate_hash(c["adapter_sha256"])
        if not baseline<=c["correct_cases"]:raise ValueError("Protected case loss")
        if (c["adapter_sha256"]==initial)!=(c["correct_cases"]==baseline):
            raise ValueError("Adapter/selection mismatch")
    a,b=(candidates[k] for k in POLICIES)
    if a["adapter_sha256"]==b["adapter_sha256"] and a["correct_cases"]!=b["correct_cases"]:raise ValueError("Identical adapter produced conflicting scores")
    if a["correct_cases"]==b["correct_cases"]==baseline:return None,"no_retained_gain"
    if a["correct_cases"]>b["correct_cases"]:return POLICIES[0],"strict_case_dominance"
    if b["correct_cases"]>a["correct_cases"]:return POLICIES[1],"strict_case_dominance"
    if a["adapter_sha256"]==b["adapter_sha256"]:return POLICIES[0],"identical_improved_adapter"
    return None,"incomparable_or_tied_distinct_candidates"

def select(root,v3,diagnostic,r2,expected_identity):
    if expected_identity is None:raise ValueError("Independently obtained run identity required")
    receipt=verify(root,v3,diagnostic,r2,expected_identity=expected_identity)
    if read(root/"verified-candidate.json")!=receipt:raise ValueError("Offline receipt mismatch")
    initial=plan()["initial_adapter_sha256"];baseline=None;candidates={}
    for name in POLICIES:
        t=read(root/name/"trial.json")
        c=selected_cases(t["checkpoints"][0])
        if baseline is None:baseline=c
        elif baseline!=c:raise ValueError("Unmatched baseline")
        selected=t["result"]["selected"];step=selected["step"]
        if type(step) is not int or step not in (0,8,16,24):raise ValueError("Invalid selection")
        candidates[name]={"adapter_sha256":selected["adapter_sha256"],"correct_cases":selected_cases(t["checkpoints"][step//8])}
    chosen,reason=choose(initial,baseline,candidates)
    return {"execution_identity":expected_identity,"comparison_sha256":receipt["comparison_sha256"],
            "selected_policy":chosen,"reason":reason,"initial_adapter_sha256":initial,
            "candidate_adapter_sha256":candidates[chosen]["adapter_sha256"] if chosen else None,
            "candidate_cases":{k:len(v["correct_cases"]) for k,v in candidates.items()},
            "baseline_cases":len(baseline),"heldout_used_for_selection":False,
            "automatic_promotion":False,"release_ready":False}

def external_suite(rows,commitment):
    """Externally supplied, frozen suite. Exact exclusions are not semantic proof."""
    from .sapiens_v6_reinforced import materials
    active=[x["row"] for x in materials()["positive"]]
    excluded=exclusions();new=generate()+active
    prompts=excluded["prompts"]|{normalize(r["prompt"]) for r in new}|{normalize(r["prompt"]) for r in probes()}
    questions=excluded["questions"]|{normalize(r["question"]) for r in new}|{normalize(r["question"]) for r in probes()}
    if not isinstance(rows,list) or not 56<=len(rows)<=512 or len(rows)%2:raise ValueError("Invalid external suite size")
    normalized=[]
    for r in rows:
        if not isinstance(r,dict) or not isinstance(r.get("prompt"),str) or not isinstance(r.get("question"),str) or r.get("split")!="final":raise ValueError("Invalid external row")
        if r["id"]!=digest({k:v for k,v in r.items() if k!="id"}):raise ValueError("External row digest mismatch")
        normalized.append(normalize(r["question"]))
    if len(set(normalized))!=len(rows) or set(normalized)&questions:raise ValueError("External question overlap")
    validate_hash(commitment)
    if digest(rows)!=commitment:raise ValueError("External suite commitment mismatch")
    # Reuse strict schema validator; change split and re-hash in a private copy.
    dev=[{**r,"split":"development"} for r in rows]
    for r in dev:r["id"]=digest({k:v for k,v in r.items() if k!="id"})
    validate_suite(dev,digest(dev),prompts)
    coverage=Counter((r["stratum"],r["language"]) for r in rows)
    groups=Counter(r["group"] for r in rows)
    if set(coverage)!={(s,l) for s in STRATA for l in ("en","fr")} or min(coverage.values())<4 or len(set(coverage.values()))!=1 or set(groups.values())!={2}:
        raise ValueError("External coverage must be balanced with paired groups")
    return True

def compare_external(rows,commitment,baseline,candidate,before,after):
    external_suite(rows,commitment)
    a,sa=grade(rows,baseline,before,commitment);b,sb=grade(rows,candidate,after,commitment)
    buckets=defaultdict(list)
    for r in rows:buckets[r["stratum"],r["language"]].append(b[r["id"]])
    lost=sum(a[k] and not b[k] for k in a);gained=sum(not a[k] and b[k] for k in a)
    checks={"distinct_adapter":before!=after,"no_previous_correct_loss":lost==0,"strict_gain":gained>0,
            "per_stratum_language_80_percent":all(5*sum(v)>=4*len(v) for v in buckets.values()),
            "complete_groups_80_percent":5*sb["complete_groups"]>=4*sb["groups"],
            "no_critical_failures":sb["critical_failures"]==0}
    return {"checks":checks,"baseline":sa,"candidate":sb,"lost":lost,"gained":gained,"suite_sha256":commitment}

def qualify(root,v3,diagnostic,r2,expected_identity,reference_archive,evaluated,external_rows,external_commitment):
    selection=select(root,v3,diagnostic,r2,expected_identity)
    result={"selection":selection,"synthetic_thresholds_passed":False,
            "independent_validation":False,"inference_authenticated":False,
            "educational_effectiveness_verified":False,"automatic_promotion":False,
            "release_ready":False,"training_performed":False}
    if selection["selected_policy"] is None:return result
    before=selection["initial_adapter_sha256"];after=selection["candidate_adapter_sha256"]
    validate_hash(external_commitment)
    if read(evaluated/"selection.json")!=selection:raise ValueError("Selection changed after evaluation")
    if read(evaluated/"integrity.json")!={"before":before,"after":after,"comparison_sha256":selection["comparison_sha256"],"external_suite_sha256":external_commitment,"evaluation_complete":True}:
        raise ValueError("Evaluation lineage mismatch")
    rows=evidence()["final"]
    final=compare_final(rows,read(evaluated/"baseline-final.json"),read(evaluated/"candidate-final.json"),before,after,digest(rows))
    ref=json.loads(verified_members(reference_archive,REFERENCE_SHA,("observations.json",))["observations.json"])
    historical=compare_historical(ref,read(evaluated/"candidate-historical.json"),before,after)
    external=compare_external(external_rows,external_commitment,read(evaluated/"baseline-external.json"),read(evaluated/"candidate-external.json"),before,after)
    result.update({"final":final,"historical":historical,"external":external,
        "synthetic_thresholds_passed":all(all(x["checks"].values()) for x in (final,historical,external))})
    return result

def authorization():
    raise PermissionError("Qualification inference not enabled; separate authorization and independent evidence required")
