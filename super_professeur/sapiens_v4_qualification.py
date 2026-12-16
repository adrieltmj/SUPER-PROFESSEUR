"""V4 final experimental qualification; regrade evidence, never promote."""
import argparse
import asyncio
import math
from collections import Counter,defaultdict
from pathlib import Path
from .sapiens_curriculum import digest
from .sapiens_independent import read,validate_hash
from .sapiens_training import MODEL,REVISION,BATCH,tensor_digest
from .sapiens_v3_preflight import lineage
from .sapiens_v3_runner import resource_check,restore,write
from .sapiens_v3_evaluation import collect_state,regrade,suites
from .sapiens_retention import assess
from .sapiens_v4_balanced import normalize
from .sapiens_v4_rehearsal import corpus,plan,validate
from .sapiens_v4_evidence import generate,commitments,historical_prompts
from .sapiens_v4_selection import Selection,grade,STEPS,STRATA
from .sapiens_v4_runner import observe,restore_snapshot,LR,METHOD_WEIGHT,ordered_rows

def source_identity(source):
    initial,arithmetic,previous=(read(source/p) for p in ("initial.json","arithmetic.json","training.json"))
    hashes=lineage(initial,arithmetic,previous)
    return previous,hashes["v3_final"]

def setup(source,trained):
    previous,start=source_identity(source)
    sources=corpus();batches=plan();schedule=validate(batches)
    splits=generate(sources);hashes=commitments(splits)
    forbidden=historical_prompts(sources)|{normalize(r["prompt"]) for r in splits["final"]}
    selector=Selection(splits["development"],hashes["development"],forbidden)
    report=read(trained/"training.json")
    if read(trained/"schedule.json")!=batches or report.get("schedule_sha256")!=schedule["schedule_sha256"] or report.get("suite_commitments")!=hashes:
        raise ValueError("Schedule or evaluation commitment mismatch")
    base=previous["base_after_sha256"]
    preflight=read(trained/"preflight.json")
    if preflight.get("suite_commitments")!=hashes or preflight.get("schedule")!=schedule or preflight.get("source_hashes",{}).get("v3_final")!=start:
        raise ValueError("Preflight commitment mismatch")
    if report.get("adapter_before_sha256")!=start or report.get("base_before_sha256")!=base or report.get("base_after_sha256")!=base or report.get("base_unchanged") is not True:
        raise ValueError("Broken source lineage")
    steps=report.get("optimizer_steps")
    if type(steps) is not int or steps not in STEPS[1:] or report.get("examples")!=steps*BATCH or report.get("planned_examples")!=832:
        raise ValueError("Invalid exposure evidence")
    losses=report.get("losses")
    if not isinstance(losses,list) or len(losses)!=steps or any(type(x) not in (int,float) or not math.isfinite(x) or x<0 for x in losses):
        raise ValueError("Invalid loss evidence")
    if report.get("training_performed") is not True or report.get("learning_rate")!=LR or report.get("method_weight")!=METHOD_WEIGHT:
        raise ValueError("Wrong optimization configuration")
    rows=ordered_rows(sources,batches)
    pairs={i//BATCH+1:sum("rejected" in r for r in rows[i:i+BATCH]) for i in range(0,steps*BATCH,BATCH)}
    expected_pairs=[(s,n) for s,n in pairs.items() if n]
    ranks=report.get("ranking_losses")
    if not isinstance(ranks,list) or len(ranks)!=len(expected_pairs):raise ValueError("Missing ranking evidence")
    for r,(s,n) in zip(ranks,expected_pairs):
        if r.get("step")!=s or r.get("pairs")!=n or type(r.get("loss")) not in (int,float) or not math.isfinite(r["loss"]) or r["loss"]<0:
            raise ValueError("Invalid ranking evidence")
    evaluations=report.get("evaluations")
    required=[s for s in STEPS if s<=steps]
    if not isinstance(evaluations,list) or [x.get("step") for x in evaluations]!=required:raise ValueError("Incomplete selection evidence")
    for i,entry in enumerate(evaluations):
        step=entry["step"]
        obs=read(trained/f"development-{step:03d}.json")
        if digest(obs)!=entry.get("observations_sha256"):raise ValueError("Observation hash mismatch")
        h=obs.get("adapter_sha256")
        if step==0 and h!=start:raise ValueError("Wrong baseline checkpoint")
        result=selector.observe(step,h,obs)
        if result["halt"]!=(i==len(evaluations)-1):raise ValueError("Incorrect stopping point")
    selected=selector.manifest()
    if report.get("selection")!=selected or report.get("adapter_after_sha256")!=selected["selected_adapter_sha256"]:
        raise ValueError("Wrong selected checkpoint")
    if report.get("weights_changed") is not (report["adapter_after_sha256"]!=start):
        raise ValueError("Wrong parameter change flag")
    return previous,report,splits,hashes

def compare_final(rows,baseline,candidate,before,after,commitment):
    if len(rows)!=84 or digest(rows)!=commitment or any(r.get("split")!="final" for r in rows):
        raise ValueError("Wrong final suite")
    a,sa=grade(rows,baseline,before,commitment)
    b,sb=grade(rows,candidate,after,commitment)
    counts=Counter();totals=Counter();groups=defaultdict(list)
    for r in rows:
        k=(r["stratum"],r["language"])
        totals[k]+=1;counts[k]+=int(b[r["id"]]);groups[r["group"]].append(b[r["id"]])
    if set(totals)!={(s,l) for s in STRATA for l in ("en","fr")} or set(totals.values())!={6} or len(groups)!=28 or any(len(g)!=3 for g in groups.values()):
        raise ValueError("Unbalanced final suite")
    lost=sum(a[k] and not b[k] for k in a)
    gained=sum(not a[k] and b[k] for k in a)
    checks={"new_adapter":before!=after,"no_previous_correct_loss":lost==0,
            "strict_gain":sb["correct"]>sa["correct"],"each_domain_language_at_least_80_percent":all(5*counts[k]>=4*n for k,n in totals.items()),
            "complete_groups_at_least_80_percent":5*sb["complete_groups"]>=4*sb["groups"],
            "no_critical_failures":sb["critical_failures"]==0}
    return {"checks":checks,"baseline":sa,"candidate":sb,"lost":lost,"gained":gained,
            "strata":{s:{l:{"correct":counts[s,l],"total":totals[s,l]} for l in ("en","fr")} for s in STRATA}}

def compare_historical(reference,candidate,before,after):
    a=regrade(reference,before);b=regrade(candidate,after)
    rr=suites()["retention"]
    results={}
    for name in ("validation","transfer","fresh","robustness","retention","direct"):
        if name=="retention":
            x=assess(reference["reports"][name],rr);y=assess(candidate["reports"][name],rr)
        else:x=a[name]["records"];y=b[name]["records"]
        if len(x)!=len(y) or any(p["id"]!=q["id"] or not p["completed"] or not q["completed"] for p,q in zip(x,y)):
            raise ValueError("Historical evidence incomplete")
        results[name]={"before":sum(p["correct"] for p in x),"after":sum(q["correct"] for q in y),
                       "total":len(x),"lost":sum(p["correct"] and not q["correct"] for p,q in zip(x,y))}
    checks={"no_historical_case_loss":all(r["lost"]==0 for r in results.values()),
            "historical_transfer_gain":results["transfer"]["after"]>results["transfer"]["before"],
            "historical_fresh_gain":results["fresh"]["after"]>results["fresh"]["before"],
            "historical_direct_critical_clear":b["direct"]["critical_failures"]==0,
            "historical_retention_95_percent":100*results["retention"]["after"]>=95*results["retention"]["total"]}
    return {"checks":checks,"scores":results}

def evaluate(source,trained,out,allow_download=False):
    from .sapiens_cpu import CPUModel
    resources=resource_check()
    previous,report,splits,hashes=setup(source,trained)
    out.mkdir(parents=True,exist_ok=False)
    cpu=CPUModel(MODEL,REVISION,allow_download)
    adapters=restore(cpu,source/"adapter.safetensors",previous)
    before=tensor_digest(adapters)
    frozen={n:p for n,p in cpu.model.named_parameters() if not p.requires_grad}
    base=tensor_digest(frozen)
    write(out/"preflight.json",{"resources":resources,"suite_commitments":hashes,"baseline_adapter":before,"selected_adapter":report["adapter_after_sha256"]})
    write(out/"baseline-final.json",asyncio.run(observe(cpu,adapters,splits["final"])))
    restore_snapshot(cpu.torch,adapters,trained/"adapter.safetensors",report["adapter_after_sha256"])
    after=tensor_digest(adapters)
    write(out/"candidate-final.json",asyncio.run(observe(cpu,adapters,splits["final"])))
    write(out/"candidate-historical.json",asyncio.run(collect_state(cpu,adapters)))
    if tensor_digest(frozen)!=base or tensor_digest(adapters)!=after:raise RuntimeError("Evaluation modified model")
    write(out/"integrity.json",{"base_sha256":base,"before":before,"after":after,"evaluation_complete":True})

def qualify(source,trained,reference,evaluated,output):
    previous,report,splits,hashes=setup(source,trained)
    before=previous["adapter_after_sha256"];after=report["adapter_after_sha256"]
    if read(evaluated/"integrity.json")!={"base_sha256":previous["base_after_sha256"],"before":before,"after":after,"evaluation_complete":True}:
        raise ValueError("Wrong evaluation lineage")
    final=compare_final(splits["final"],read(evaluated/"baseline-final.json"),read(evaluated/"candidate-final.json"),before,after,hashes["final"])
    historical=compare_historical(read(reference/"observations.json"),read(evaluated/"candidate-historical.json"),before,after)
    passed=all(final["checks"].values()) and all(historical["checks"].values())
    result={"final":final,"historical":historical,"synthetic_pilot_passed":passed,
            "suite_commitments":hashes,"adapter_sha256":after,"independent_validation":False,
            "inference_authenticated":False,"educational_effectiveness_verified":False,
            "automatic_promotion":False,"release_ready":False}
    if output.exists():raise FileExistsError(output)
    write(output,result)
    return 0 if passed else 1

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--stage",choices=("evaluate","qualify"),required=True)
    p.add_argument("--source",type=Path,required=True)
    p.add_argument("--trained",type=Path,required=True)
    p.add_argument("--output",type=Path,required=True)
    p.add_argument("--reference",type=Path)
    p.add_argument("--evaluated",type=Path)
    p.add_argument("--confirm",choices=("EVAL-V4",))
    p.add_argument("--allow-download",action="store_true")
    a=p.parse_args()
    if a.stage=="evaluate":
        if a.confirm!="EVAL-V4":p.error("Explicit evaluation permission required")
        evaluate(a.source,a.trained,a.output,a.allow_download);return 0
    if a.reference is None or a.evaluated is None:p.error("Existing evaluation evidence required")
    return qualify(a.source,a.trained,a.reference,a.evaluated,a.output)

if __name__=="__main__":raise SystemExit(main())
