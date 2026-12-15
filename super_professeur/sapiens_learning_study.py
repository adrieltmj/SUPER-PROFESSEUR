"""Precommitted, anonymized human-learning pilot. No learner data collection API."""
import argparse
import json
import re
from pathlib import Path
from fractions import Fraction
from .sapiens_independent import digest, validate_hash, read

DIMENSIONS=("accuracy","method","clarity","adaptation","autonomy")
ARMS=("candidate","comparison")
MIN_PER_ARM=10
MIN_DELAY_HOURS=168

def identifier(v):
    return isinstance(v,str) and re.fullmatch(r"[A-Za-z0-9_-]{1,80}",v) is not None

def validate_plan(plan):
    fields={"candidate","comparison","pretest_sha256","posttest_sha256","delayed_sha256","rubric_sha256","assignments"}
    if not isinstance(plan,dict) or set(plan)!=fields:raise ValueError("Invalid study plan")
    for k in ("candidate","comparison"):
        if not isinstance(plan[k],str) or not 1<=len(plan[k])<=300:raise ValueError("Invalid intervention identity")
    if plan["candidate"]==plan["comparison"]:raise ValueError("Identical interventions")
    for k in fields-{"candidate","comparison","assignments"}:validate_hash(plan[k])
    if len({plan[k] for k in ("pretest_sha256","posttest_sha256","delayed_sha256")})!=3:raise ValueError("Distinct tests required")
    assignments=plan["assignments"]
    if not isinstance(assignments,dict) or not 20<=len(assignments)<=200:raise ValueError("Invalid assignment count")
    if any(not identifier(k) or v not in ARMS for k,v in assignments.items()):raise ValueError("Invalid assignment")
    if any(sum(v==arm for v in assignments.values())<MIN_PER_ARM for arm in ARMS):raise ValueError("Insufficient enrollment")
    return assignments

def integer(v,lo,hi):
    return type(v) is int and lo<=v<=hi

def analyze(plan,pinned_sha256,observations,review):
    validate_hash(pinned_sha256)
    assignments=validate_plan(plan)
    if digest(plan)!=pinned_sha256:raise ValueError("Study plan commitment mismatch")
    if not isinstance(observations,list) or len(observations)!=len(assignments):raise ValueError("Every enrolled participant must be accounted for")
    seen=set()
    groups={a:[] for a in ARMS}
    for r in observations:
        if not isinstance(r,dict) or set(r)!={"id","pre","post","delayed","delay_hours","unassisted","rubric","critical_error"}:raise ValueError("Invalid observation fields")
        i=r["id"]
        if not identifier(i) or i not in assignments or i in seen:raise ValueError("Unexpected participant")
        seen.add(i)
        # Missing outcomes are explicit, never silently excluded.
        if any(r[k] is not None and not integer(r[k],0,100) for k in ("pre","post","delayed")):raise ValueError("Invalid assessment score")
        if r["delay_hours"] is not None and not integer(r["delay_hours"],0,8760):raise ValueError("Invalid delay")
        if type(r["unassisted"]) is not bool or type(r["critical_error"]) is not bool:raise ValueError("Invalid observation flag")
        rubric=r["rubric"]
        if rubric is not None and (not isinstance(rubric,dict) or set(rubric)!=set(DIMENSIONS) or any(not integer(v,0,4) for v in rubric.values())):raise ValueError("Invalid rubric")
        groups[assignments[i]].append(r)
    binding={"plan_sha256":pinned_sha256,"observations_sha256":digest(observations)}
    flags=("consent_reviewed","allocation_reviewed","equivalent_tests_reviewed","blinded_scoring_reviewed","no_assistance_reviewed","data_privacy_reviewed")
    if not isinstance(review,dict) or set(review)!=set(binding)|set(flags)|{"reviewer"}:raise ValueError("Review required")
    if not identifier(review["reviewer"]) or any(review[k]!=v for k,v in binding.items()) or any(review[k] is not True for k in flags):raise ValueError("Review incomplete or unbound")
    def complete(r):
        return all(r[k] is not None for k in ("pre","post","delayed","delay_hours","rubric"))
    all_complete=all(complete(r) for r in observations)
    metrics={}
    for arm,rows in groups.items():
        n=len(rows)
        valid=[r for r in rows if complete(r)]
        # Do not compute favorable complete-case averages when participants drop out.
        if len(valid)!=n:
            metrics[arm]={"enrolled":n,"complete":len(valid),"gain":None,"delayed_gain":None,"pre":None,"delayed":None,"rubric":None}
        else:
            mean=lambda vals:Fraction(sum(vals),n)
            metrics[arm]={"enrolled":n,"complete":n,
                "gain":mean([r["post"]-r["pre"] for r in rows]),
                "delayed_gain":mean([r["delayed"]-r["pre"] for r in rows]),
                "pre":mean([r["pre"] for r in rows]),"delayed":mean([r["delayed"] for r in rows]),
                "rubric":{d:mean([r["rubric"][d] for r in rows]) for d in DIMENSIONS}}
    c,b=metrics["candidate"],metrics["comparison"]
    checks={"all_outcomes_complete":all_complete,
            "unassisted_assessments":all(r["unassisted"] for r in observations),
            "delayed_at_least_7_days":all(r["delay_hours"] is not None and r["delay_hours"]>=MIN_DELAY_HOURS for r in observations),
            "zero_candidate_critical_errors":not any(r["critical_error"] for r in groups["candidate"]),
            "baseline_balance":all_complete and abs(c["pre"]-b["pre"])<=10,
            "candidate_gain_at_least_15_points":all_complete and c["gain"]>=15,
            "gain_advantage_at_least_5_points":all_complete and c["gain"]-b["gain"]>=5,
            "delayed_gain_advantage_at_least_5_points":all_complete and c["delayed_gain"]-b["delayed_gain"]>=5,
            "delayed_score_at_least_80":all_complete and c["delayed"]>=80,
            "rubric_minimum_3_of_4":all_complete and all(v>=3 for v in c["rubric"].values())}
    def serial(x):
        if isinstance(x,Fraction):return float(x)
        if isinstance(x,dict):return {k:serial(v) for k,v in x.items()}
        return x
    return {"plan_sha256":pinned_sha256,"review_sha256":digest(review),"observations_sha256":digest(observations),
            "metrics":serial(metrics),"checks":checks,"pilot_thresholds_met":all(checks.values()),
            "reviewer_attestation_received":True,"independent_review_authenticated":False,
            "causal_effect_established":False,"general_pedagogical_effectiveness_certified":False,"automatic_promotion":False}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ("plan","observations","review","output"):p.add_argument("--"+k,type=Path,required=True)
    p.add_argument("--plan-sha256",required=True)
    a=p.parse_args()
    result=analyze(read(a.plan),a.plan_sha256,read(a.observations),read(a.review))
    with a.output.open("x",encoding="utf-8") as f:json.dump(result,f,indent=2)
    print(json.dumps(result,indent=2))
    return 0 if result["pilot_thresholds_met"] else 1

if __name__=="__main__":raise SystemExit(main())
