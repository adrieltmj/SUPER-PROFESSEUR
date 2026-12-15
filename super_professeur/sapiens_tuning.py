"""Predeclare small validation-only epoch search; no automatic training or transfer access."""
import argparse
import json
from pathlib import Path
from .science import digest
from .sapiens_multitask_gpu import configuration,read_json
from .sapiens_unified import grade

def candidates():
    return [{"id":f"epoch-{n}","configuration":configuration("lora",n,4)} for n in (1,2,3)]

def choose(trials,grader=grade):
    allowed={r["id"]:r["configuration"] for r in candidates()}
    if not isinstance(trials,list) or len(trials)!=3:raise ValueError("All three predeclared candidates required")
    seen=set();scores=[]
    for t in trials:
        if not isinstance(t,dict) or set(t)!={"id","configuration","validation_outputs"} or t["id"] not in allowed or t["id"] in seen or t["configuration"]!=allowed[t["id"]]:
            raise ValueError("Invalid candidate")
        seen.add(t["id"]);r=grader("validation",t["validation_outputs"])
        worst=min(v["correct"]/v["total"] for v in r["sources"].values())
        scores.append({"id":t["id"],"epochs":t["configuration"]["epochs"],"correct":r["correct"],"total":r["total"],
                       "worst_source_accuracy":worst,"validation_outputs_sha256":digest(t["validation_outputs"])})
    scores.sort(key=lambda s:(-s["worst_source_accuracy"],-s["correct"],s["epochs"]))
    return {"selected":scores[0]["id"],"scores":scores,"selection_split":"validation",
            "transfer_used_for_selection":False,"independent_execution_verified":False,
            "external_quality_gate_passed":False,"automatic_promotion":False}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--trials",type=Path)
    a=p.parse_args()
    print(json.dumps(choose(read_json(a.trials,32*1024**2)) if a.trials else candidates(),indent=2))
if __name__=="__main__":main()
