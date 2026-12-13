"""Offline V4 quality gate; never promotes an adapter or launches training."""
import argparse
import json
import re
from pathlib import Path
from .logos_expansion import curriculum_v4,BASE_SHA,V3_SHA,EPOCHS,LR,TOKEN_BUDGET,load_previous
from .logos_reasoning_pilot import curriculum,metrics
from .logos_intensive import normalize
from .logos_adaptive import _answer
from .logos_retention import retention
from .sapiens_training import MODEL,REVISION

def rescore(rows,records):
    if [r["id"] for r in records]!=[r["id"] for r in rows]:
        raise ValueError("Evaluation identity mismatch")
    result=[]
    for row,record in zip(rows,records):
        if type(record.get("raw")) is not str or len(record["raw"])>4096:
            raise ValueError("Invalid recorded output")
        answer=normalize(record["raw"])
        parsed=_answer(answer,row["topic"])
        correct=parsed is not None and parsed==_answer(row["expected"],row["topic"])
        if record.get("correct") is not correct or record.get("format_valid") is not (parsed is not None):
            raise ValueError("Reported score differs from independent rescoring")
        result.append({"id":row["id"],"correct":correct,"format_valid":parsed is not None,"raw":record["raw"]})
    return result

def assess(previous,candidate):
    if (candidate["model"],candidate["revision"])!=(MODEL,REVISION):
        raise ValueError("Model mismatch")
    t,m=candidate["training"],candidate["manifest"]
    checks={
        "parent_digest":t["adapter_before_sha256"]==m["parent_adapter_sha256"]==V3_SHA,
        "frozen_base":t["base_before_sha256"]==t["base_after_sha256"]==BASE_SHA and t["base_unchanged"] is True,
        "adapter_changed":bool(re.fullmatch("[0-9a-f]{64}",t["adapter_after_sha256"])) and t["adapter_after_sha256"]!=V3_SHA and t["weights_changed"] is True,
        "schedule":t["examples"]==96 and t["epochs"]==EPOCHS and t["optimizer_steps"]==48 and t["learning_rate"]==LR,
        "budget":type(m["input_tokens_all_epochs"]) is int and 0<m["input_tokens_all_epochs"]<=TOKEN_BUDGET and m["token_budget"]==TOKEN_BUDGET,
        "replay":m["replay_examples"]==m["new_examples"]==48,
        "no_held_out_training":m["held_out_used"] is False,
        "restoration_reported":candidate["restored_v3_outputs_identical"] is True,
        "no_promotion":candidate["automatic_promotion"] is False}
    old,new=curriculum(),curriculum_v4()
    compared={}
    old_after={}
    for group,data,splits in (("old_skills",old,("development","transfer")),("new_skills",new,("validation","transfer"))):
        compared[group]={}
        for split in splits:
            block=candidate[group][split]
            before=rescore(data[split],block["before"])
            after=rescore(data[split],block["after"])
            comparison=metrics(before,after)
            if block["comparison"]!=comparison:
                raise ValueError("Paired metrics mismatch")
            compared[group][split]=comparison
            if group=="old_skills":
                archived=rescore(data[split],previous[split]["after"])
                if before!=archived:
                    raise ValueError("Restored outputs differ from V3")
                old_after[split]={"after":after}
    retained=retention(previous,old_after)
    if retained!=candidate["retention"]:
        raise ValueError("Retention report mismatch")
    checks["no_old_answer_regression"]=all(v["regressions"]==0 for v in compared["old_skills"].values())
    checks["no_old_trace_regression"]=retained["no_observed_regression"]
    for split,v in compared["new_skills"].items():
        checks["new_"+split+"_gain"]=v["after_correct"]>v["before_correct"]
        checks["new_"+split+"_no_regression"]=v["regressions"]==0
    return {"checks":checks,"comparison":compared,"retention":retained,
            "eligible_for_manual_review":all(checks.values()),
            "automatic_promotion":False,"external_quality_gate_passed":False,
            "scope":"report consistency and narrow repeated diagnostics; no independent weight provenance or broad capability certification"}

def read_report(path):
    with Path(path).open("rb") as f:
        raw=f.read(2*1024*1024+1)
    if len(raw)>2*1024*1024:
        raise ValueError("Oversized report")
    return json.loads(raw)

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--previous",type=Path,required=True,help="V3 artifact directory")
    p.add_argument("--candidate",type=Path,required=True,help="V4 report.json")
    a=p.parse_args()
    result=assess(load_previous(a.previous),read_report(a.candidate))
    print(json.dumps(result,indent=2))
    raise SystemExit(0 if result["eligible_for_manual_review"] else 1)
