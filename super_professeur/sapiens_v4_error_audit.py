"""Offline V3 error audit. Aggregated evidence only; never a training corpus."""
import argparse
import json
from collections import Counter
from pathlib import Path
from .sapiens_v3_evaluation import compare,suites
from .sapiens_retention import assess
from .sapiens_independent import read
from .sapiens_v3_preflight import lineage

NAMES=("baseline_v2","v3_arithmetic","v3_final")

def transitions(before,after):
    if len(before)!=len(after):raise ValueError("Unequal case counts")
    counts=Counter()
    for x,y in zip(before,after):
        if x["id"]!=y["id"] or x["completed"] is not True or y["completed"] is not True:
            raise ValueError("Unpaired or incomplete observations")
        if type(x["correct"]) is not bool or type(y["correct"]) is not bool:
            raise ValueError("Invalid grade")
        counts["kept" if x["correct"] and y["correct"] else "lost" if x["correct"] else "gained" if y["correct"] else "still_wrong"]+=1
    return {k:counts[k] for k in ("kept","lost","gained","still_wrong")}

def concentration(records):
    if not records or any(r.get("completed") is not True or not isinstance(r.get("output"),str) for r in records):
        raise ValueError("Incomplete output evidence")
    # No prompts, exact outputs, or held-out case identifiers exported.
    values=Counter(" ".join(r["output"].casefold().split()) for r in records)
    return {"total":len(records),"distinct_normalized_outputs":len(values),
            "most_common_count":max(values.values()),
            "yes_count":values["yes"],"no_count":values["no"],
            "oui_count":values["oui"],"non_count":values["non"]}

def audit(states,hashes):
    comparison=compare(states,hashes)
    scores=comparison["scores"]
    retention_rows=suites()["retention"]
    result={}
    for suite in ("validation","transfer","fresh","robustness","retention","direct"):
        records={}
        for name in NAMES:
            if suite=="retention":records[name]=assess(states[name]["reports"][suite],retention_rows)
            else:records[name]=scores[name][suite]["records"]
        result[suite]={"scores":{name:sum(r["correct"] for r in records[name]) for name in NAMES},
                       "total":len(records[NAMES[0]]),
                       "baseline_to_final":transitions(records[NAMES[0]],records[NAMES[2]]),
                       "arithmetic_to_final":transitions(records[NAMES[1]],records[NAMES[2]]),
                       "output_concentration":{name:concentration(states[name]["reports"][suite]["records"]) for name in NAMES}}
    return {"suite_sha256":comparison["suite_sha256"],"model_hashes":hashes,
            "suites":result,"failed_checks":[k for k,v in comparison["checks"].items() if not v],
            "direct_domains":scores[NAMES[2]]["direct"]["domains"],
            "robustness_correct_by_variant":scores[NAMES[2]]["robustness"]["variants"],
            "training_examples_exported":0,"training_performed":False,
            "independent_validation":False,"release_ready":False}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for arg in ("baseline","arithmetic","final","lineage-source","output"):
        p.add_argument("--"+arg,type=Path,required=True)
    a=p.parse_args()
    src=a.lineage_source
    hashes=lineage(read(src/"initial.json"),read(src/"arithmetic.json"),read(src/"training.json"))
    states=dict(zip(NAMES,(read(a.baseline/"observations.json"),read(a.arithmetic/"observations.json"),read(a.final/"observations.json"))))
    report=audit(states,hashes)
    with a.output.open("x",encoding="utf-8") as f:json.dump(report,f,indent=2,allow_nan=False)
    return 0

if __name__=="__main__":raise SystemExit(main())
