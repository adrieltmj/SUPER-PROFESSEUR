"""Offline regrading of the corrective V2 experiment; never authorizes release."""
import argparse
import json
import math
from pathlib import Path
from .sapiens_independent import read, digest, validate_hash
from .sapiens_curriculum_v2 import generate, validate
from .sapiens_generalization import generate as robustness
from .sapiens_retention import anchors, generate as retention, compare as compare_retention
from .sapiens_replay_v2 import prepare, summarize
from .sapiens_multidisciplinary import compare as compare_direct
from .sapiens_training import MODEL, REVISION, BATCH

def regrade(report):
    if not isinstance(report,dict) or report.get("model")!=MODEL or report.get("revision")!=REVISION:
        raise ValueError("Wrong experimental base")
    splits=generate()
    if report["corpus"]!=validate(splits):raise ValueError("Corpus mismatch")
    target,control,selection=prepare(report["training_observations"])
    rehearsal=anchors()
    selection["anchor_ids"]=[r["id"] for r in rehearsal]
    selection["total_examples_per_arm"]=len(target)+len(rehearsal)
    selection["total_optimizer_steps_per_arm"]=(len(target)+len(rehearsal))//BATCH
    if report["selection"]!=selection:raise ValueError("Selection mismatch")
    initial=report["initial"]
    def stage(t,n):
        for k in ("adapter_before_sha256","adapter_after_sha256","base_before_sha256","base_after_sha256"):
            validate_hash(t[k])
        losses=t.get("losses")
        return (isinstance(losses,list) and len(losses)==n//BATCH
                and all(type(v) in (int,float) and math.isfinite(v) and v>=0 for v in losses)
                and t.get("epochs")==1
                and type(t["examples"]) is int and t["examples"]==n
                and type(t["optimizer_steps"]) is int and t["optimizer_steps"]==n//BATCH
                and t["weights_changed"] is True and t["base_unchanged"] is True
                and t["adapter_before_sha256"]!=t["adapter_after_sha256"]
                and t["base_before_sha256"]==t["base_after_sha256"])
    checks={"initial_training_metadata":stage(initial,len(splits["train"]))}
    for name in ("control","targeted"):
        t=report["training"][name]
        checks[name+"_training_metadata"]=stage(t,selection["total_examples_per_arm"])
        checks[name+"_same_start"]=t["adapter_before_sha256"]==initial["adapter_after_sha256"] and t["base_before_sha256"]==initial["base_after_sha256"]
    suites={"validation":splits["validation"],"transfer":splits["transfer"],"robustness":robustness()}
    result=summarize(report["shared"],report["reports"]["control"],report["reports"]["targeted"],suites)
    checks.update(result["checks"])
    legacy=retention()
    ret={k:compare_retention(report["retention_reference"],report["retention_reports"][k],legacy) for k in ("control","targeted")}
    checks["targeted_retention"]=ret["targeted"]["retention_passed"]
    checks["retention_not_worse_than_control"]=ret["targeted"]["after_correct"]>=ret["control"]["after_correct"]
    direct=report["direct_reports"]
    if set(direct)!={"shared","control","targeted"}:raise ValueError("Full multidisciplinary observations required")
    for name,t in (("shared",initial),("control",report["training"]["control"]),("targeted",report["training"]["targeted"])):
        expected=MODEL+"@"+REVISION+"#adapter:"+t["adapter_after_sha256"]
        if direct[name]["model_identity"]!=expected:raise ValueError("Adapter identity mismatch")
    d=compare_direct(direct["shared"],direct["control"],direct["targeted"])
    checks.update({"direct_"+k:v for k,v in d["checks"].items()})
    return {"report_sha256":digest(report),"checks":checks,"pilot_thresholds_met":all(checks.values()),
            "training_metadata_authenticated":False,"weights_independently_verified":False,
            "independent_neural_evaluation":False,"logos_compatibility_verified":False,
            "human_learning_effectiveness_verified":False,"hardware_qualified":False,
            "release_ready":False,"automatic_promotion":False}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--report",type=Path,required=True)
    p.add_argument("--output",type=Path,required=True)
    a=p.parse_args()
    result=regrade(read(a.report))
    with a.output.open("x",encoding="utf-8") as f:json.dump(result,f,indent=2)
    print(json.dumps(result,indent=2))
    return 0 if result["pilot_thresholds_met"] else 1
if __name__=="__main__":raise SystemExit(main())
