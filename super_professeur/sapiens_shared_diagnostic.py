"""Evaluate a saved shared V2 adapter without further training or promotion."""
import argparse
import asyncio
import json
from pathlib import Path
from .sapiens_training import MODEL,REVISION,RANK,ALPHA,attach,tensor_digest,evaluate,score
from .sapiens_curriculum_v2 import generate,validate
from .sapiens_generalization import generate as robustness,assess
from .sapiens_retention import generate as retention,compare as compare_retention
from .sapiens_multidisciplinary import generate as direct_suite,observe
from .sapiens_independent import grade,digest,read

def training_diagnostic(rows,report):
    records=report.get("records")
    if not isinstance(records,list) or len(records)!=len(rows) or report.get("total")!=len(rows):
        raise ValueError("Incomplete diagnostic")
    correct=0
    for row,obs in zip(rows,records):
        if obs.get("id")!=row["id"] or obs.get("completed") is not True or not isinstance(obs.get("output"),str) or len(obs["output"])>4096:
            raise ValueError("Invalid diagnostic observation")
        correct+=int(score(obs["output"],row)["correct"])
    return {"correct":correct,"total":len(rows),"errors":len(rows)-correct,
            "targeted_replay_possible":len(rows)-correct>=4}

def summary(splits,reports,identity):
    scores={}
    for k in ("validation","transfer"):
        scores[k]=training_diagnostic(splits[k],reports[k])
    rob=assess(reports["robustness"],robustness())
    ret=compare_retention(reports["retention"],reports["retention"])
    prompts,key=direct_suite()
    direct=grade(prompts,key,reports["direct"],identity,digest(key))
    checks={"validation":scores["validation"]["correct"]>=36,"transfer":scores["transfer"]["correct"]>=36,
            "robustness":rob["robust_groups"]>=18 and all(r["completed"] for r in rob["records"]) and sum(r["correct"] for r in rob["records"])>=54,
            "retention":ret["retention_passed"],"multidisciplinary":direct["objective_thresholds_met"]}
    return {"scores":scores,"robustness":rob,"retention":ret,"multidisciplinary":direct,
            "checks":checks,"shared_diagnostic_passed":all(checks.values()),
            "targeted_comparison_performed":False,"independent_validation":False,
            "automatic_promotion":False,"release_ready":False}

def restore(cpu,source,initial):
    from safetensors import safe_open
    from safetensors.torch import load_file
    if initial.get("examples")!=384 or initial.get("optimizer_steps")!=96 or initial.get("weights_changed") is not True or initial.get("base_unchanged") is not True:
        raise ValueError("Unexpected initial metadata")
    adapters=attach(cpu.model,cpu.torch)
    frozen={n:p for n,p in cpu.model.named_parameters() if not p.requires_grad}
    if tensor_digest(frozen)!=initial["base_after_sha256"] or initial["base_before_sha256"]!=initial["base_after_sha256"]:
        raise ValueError("Frozen base digest mismatch")
    with safe_open(str(source),framework="pt",device="cpu") as f:
        if f.metadata()!={"model":MODEL,"revision":REVISION,"rank":str(RANK),"alpha":str(ALPHA)}:
            raise ValueError("Adapter metadata mismatch")
    saved=load_file(str(source),device="cpu")
    if set(saved)!=set(adapters) or tensor_digest(saved)!=initial["adapter_after_sha256"]:
        raise ValueError("Adapter digest mismatch")
    with cpu.torch.no_grad():
        for n,p in adapters.items():
            if p.shape!=saved[n].shape or p.dtype!=saved[n].dtype or not cpu.torch.isfinite(saved[n]).all():
                raise ValueError("Adapter tensor mismatch")
            p.copy_(saved[n])
    if tensor_digest(adapters)!=initial["adapter_after_sha256"]:raise ValueError("Restored digest mismatch")
    cpu.model.eval()
    return adapters

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source",type=Path,required=True)
    p.add_argument("--output",type=Path,required=True)
    p.add_argument("--allow-download",action="store_true")
    a=p.parse_args()
    if not a.allow_download:p.error("Explicit download permission required")
    from .sapiens_cpu import CPUModel
    initial=read(a.source/"initial.json")
    a.output.mkdir(parents=True,exist_ok=False)
    cpu=CPUModel(MODEL,REVISION,True)
    adapters=restore(cpu,a.source/"shared.safetensors",initial)
    splits=generate()
    suites={k:splits[k] for k in ("train","validation","transfer")}
    suites.update(robustness=robustness(),retention=retention())
    reports={}
    for k,rows in suites.items():
        reports[k]=asyncio.run(evaluate(cpu,rows))
        (a.output/(k+".json")).write_text(json.dumps(reports[k],indent=2),encoding="utf-8")
        print(k,{n:v for n,v in reports[k].items() if n!="records"},flush=True)
    reports["direct"]=asyncio.run(observe(cpu,adapters))
    (a.output/"direct.json").write_text(json.dumps(reports["direct"],indent=2),encoding="utf-8")
    if tensor_digest(adapters)!=initial["adapter_after_sha256"]:raise ValueError("Adapter changed during evaluation")
    identity=MODEL+"@"+REVISION+"#adapter:"+initial["adapter_after_sha256"]
    result=summary(splits,reports,identity)
    result["training_diagnostic"]=training_diagnostic(splits["train"],reports["train"])
    result["source_initial"]=initial
    result["corpus"]=validate(splits)
    result["additional_training_performed"]=False
    (a.output/"summary.json").write_text(json.dumps(result,indent=2),encoding="utf-8")
    print(json.dumps({k:result[k] for k in ("checks","scores","training_diagnostic","shared_diagnostic_passed")}),flush=True)
    return 0 if result["shared_diagnostic_passed"] else 1
if __name__=="__main__":raise SystemExit(main())
