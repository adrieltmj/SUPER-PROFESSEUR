"""Matched, training-only targeted continuation for the V2 pilot."""
import argparse
import asyncio
import json
import random
from collections import Counter, defaultdict, deque
from pathlib import Path
from .sapiens_curriculum import digest
from .sapiens_curriculum_v2 import generate, validate
from .sapiens_training import MODEL, REVISION, RANK, ALPHA, BATCH, score, train, evaluate, tensor_digest
from .sapiens_generalization import generate as robustness_suite, assess

MAX_EXTRA = 96
SEED = 2026121504

def prepare(report):
    splits = generate()
    rows = splits["train"]
    lookup = {r["id"]: r for r in rows}
    if not isinstance(report, dict) or type(report.get("total")) is not int or report["total"] != len(rows):
        raise ValueError("Incorrect observation size")
    records = report.get("records")
    if not isinstance(records, list) or len(records) != len(rows):
        raise ValueError("Incomplete observations")
    errors, pools = defaultdict(deque), defaultdict(list)
    counts, seen = Counter(), set()
    for r in rows:
        pools[(r["family"], r["language"])].append(r["id"])
    for obs in records:
        if not isinstance(obs, dict):
            raise ValueError("Invalid observation")
        ident = obs.get("id")
        if not isinstance(ident, str) or ident not in lookup or ident in seen:
            raise ValueError("Unknown or duplicate training ID")
        seen.add(ident)
        text, done = obs.get("output"), obs.get("completed")
        if type(done) is not bool or not isinstance(text, str) or len(text)>4096 or (not done and text):
            raise ValueError("Invalid observation")
        if not done:
            counts["provider_failure"] += 1
            continue
        r = lookup[ident]
        grade = score(text, r)
        if grade["correct"]:
            counts["correct"] += 1
            continue
        counts["wrong_answer" if grade["candidate"] else "invalid_plan"] += 1
        errors[(r["family"], r["language"])].append(ident)
    if counts["provider_failure"]:
        raise ValueError("Incomplete diagnostic; retry before training")
    for k in errors:
        errors[k] = deque(sorted(errors[k]))
    selected = []
    while len(selected) < MAX_EXTRA:
        n = len(selected)
        for k in sorted(errors):
            if errors[k] and len(selected) < MAX_EXTRA:
                selected.append(errors[k].popleft())
        if n == len(selected):
            break
    if not selected:
        raise ValueError("No observed errors to target")
    # Full batches, fixed matched exposure. Do not pad by repeating errors.
    # Fewer than four errors is insufficient for this experiment.
    selected = selected[:len(selected)//BATCH*BATCH]
    if not selected:
        raise ValueError("Insufficient errors for a matched batch")
    rng = random.Random(SEED)
    chosen_counts = Counter((lookup[i]["family"], lookup[i]["language"]) for i in selected)
    control = []
    for k, n in sorted(chosen_counts.items()):
        control.extend(rng.sample(sorted(pools[k]), n))
    target = [lookup[i] for i in selected]
    # Match arm positions by family and language so deterministic shuffling
    # yields identical family/language composition in every batch.
    control_buckets = defaultdict(deque)
    for i in control:
        r = lookup[i]
        control_buckets[(r["family"],r["language"])].append(i)
    control = [control_buckets[(r["family"],r["language"])].popleft() for r in target]
    baseline = [lookup[i] for i in control]
    info = {"corpus_sha256":digest(splits),"observation_sha256":digest(sorted(records,key=lambda r:r["id"])),
            "categories":dict(counts),"target_ids":selected,"control_ids":control,
            "overlap":len(set(selected)&set(control)),"examples_per_arm":len(selected),
            "optimizer_steps_per_arm":len(selected)//BATCH,"evaluation_examples_used":0}
    return target, baseline, info

def summarize(shared, control, targeted, suites):
    out = {}
    checks = {}
    for name, rows in suites.items():
        # Recompute from raw outputs, using the existing strict grouped
        # evaluator on robustness and the canonical scorer on other splits.
        def graded(report):
            if name == "robustness":
                result = assess(report, rows)
                return result["records"], result["robust_groups"]
            records = report.get("records")
            if report.get("total") != len(rows) or not isinstance(records,list) or len(records)!=len(rows):
                raise ValueError("Invalid report size")
            results = []
            for obs, row in zip(records, rows):
                if obs.get("id") != row["id"] or type(obs.get("completed")) is not bool or not isinstance(obs.get("output"),str) or len(obs["output"])>4096 or (not obs["completed"] and obs["output"]):
                    raise ValueError("Invalid observation")
                results.append({"id":row["id"],"completed":obs["completed"],
                                "correct":obs["completed"] and score(obs["output"],row)["correct"]})
            return results, None
        s,sg = graded(shared[name]); c,cg = graded(control[name]); t,tg = graded(targeted[name])
        ns,nc,nt = (sum(r["correct"] for r in z) for z in (s,c,t))
        checks[name+"_complete"] = all(r["completed"] for z in (s,c,t) for r in z)
        checks[name+"_threshold"] = 4*nt >= 3*len(rows)
        checks[name+"_no_shared_regression"] = all(not x["correct"] or y["correct"] for x,y in zip(s,t))
        checks[name+"_not_worse_than_control"] = nt>=nc
        out[name] = {"total":len(rows),"shared":ns,"control":nc,"targeted":nt}
        if name=="robustness":
            out[name]["robust_groups"]={"shared":sg,"control":cg,"targeted":tg}
            checks["robust_groups_threshold"]=tg>=18
            checks["robust_groups_not_worse_than_control"]=tg>=cg
    checks["transfer_gain_over_control"]=out["transfer"]["targeted"]>out["transfer"]["control"]
    return {"scores":out,"checks":checks,"targeted_pilot_passed":all(checks.values()),
            "independent_validation":False,"automatic_promotion":False}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--allow-download",action="store_true")
    p.add_argument("--multidisciplinary-check",action="store_true")
    p.add_argument("--output",type=Path,required=True)
    a=p.parse_args()
    if not a.allow_download:p.error("Explicit model download permission required")
    from .sapiens_cpu import CPUModel
    from safetensors.torch import save_file
    splits=generate(); manifest=validate(splits)
    a.output.mkdir(parents=True,exist_ok=False)
    cpu=CPUModel(MODEL,REVISION,True)
    adapters,initial=train(cpu,splits["train"])
    snapshot={n:p.detach().clone() for n,p in adapters.items()}
    save_file({n:p.detach().cpu().contiguous() for n,p in adapters.items()},
              str(a.output/"shared.safetensors"),metadata={"model":MODEL,"revision":REVISION,"rank":str(RANK),"alpha":str(ALPHA)})
    (a.output/"initial.json").write_text(json.dumps(initial,indent=2),encoding="utf-8")
    observations=asyncio.run(evaluate(cpu,splits["train"]))
    (a.output/"training_observations.json").write_text(json.dumps(observations,indent=2),encoding="utf-8")
    from .sapiens_shared_diagnostic import training_diagnostic,summary as shared_summary
    diagnostic=training_diagnostic(splits["train"],observations)
    if not diagnostic["targeted_replay_possible"]:
        # No valid matched batch: measure held-out performance without inventing errors.
        from .sapiens_retention import generate as retention_suite
        from .sapiens_multidisciplinary import observe
        reports={k:asyncio.run(evaluate(cpu,splits[k])) for k in ("validation","transfer")}
        reports["robustness"]=asyncio.run(evaluate(cpu,robustness_suite()))
        reports["retention"]=asyncio.run(evaluate(cpu,retention_suite()))
        reports["direct"]=asyncio.run(observe(cpu,adapters))
        identity=MODEL+"@"+REVISION+"#adapter:"+initial["adapter_after_sha256"]
        if tensor_digest(adapters)!=initial["adapter_after_sha256"]:raise ValueError("Adapter changed during evaluation")
        result=shared_summary(splits,reports,identity)
        result["training_diagnostic"]=diagnostic
        result["reason"]="insufficient_training_errors_for_matched_replay"
        result["additional_training_performed"]=False
        (a.output/"shared-diagnostic.json").write_text(json.dumps({"result":result,"reports":reports,"initial":initial,"corpus":manifest},indent=2),encoding="utf-8")
        print(json.dumps({"checks":result["checks"],"training_diagnostic":diagnostic,"targeted_comparison_performed":False}),flush=True)
        return 0 if result["shared_diagnostic_passed"] else 1
    target,control,selection=prepare(observations)
    from .sapiens_retention import anchors, generate as retention_suite, compare as compare_retention
    rehearsal=anchors()
    target=target+rehearsal;control=control+rehearsal
    selection["anchor_ids"]=[r["id"] for r in rehearsal]
    selection["total_examples_per_arm"]=len(target)
    selection["total_optimizer_steps_per_arm"]=len(target)//BATCH
    retention_rows=retention_suite()
    suites={"validation":splits["validation"],"transfer":splits["transfer"],"robustness":robustness_suite()}
    def evaluate_all():return {k:asyncio.run(evaluate(cpu,v)) for k,v in suites.items()}
    shared=evaluate_all()
    retention_reference=asyncio.run(evaluate(cpu,retention_rows))
    retention_reports={}
    direct_reports={}
    if a.multidisciplinary_check:
        from .sapiens_multidisciplinary import observe,compare as compare_direct
        direct_reports["shared"]=asyncio.run(observe(cpu,adapters))
    reports={}; training={}
    for name,rows in (("control",control),("targeted",target)):
        with cpu.torch.no_grad():
            for n,param in adapters.items():param.copy_(snapshot[n])
        if tensor_digest(adapters)!=initial["adapter_after_sha256"]:raise RuntimeError("Shared snapshot mismatch")
        _,training[name]=train(cpu,rows,existing_adapters=adapters)
        reports[name]=evaluate_all()
        retention_reports[name]=asyncio.run(evaluate(cpu,retention_rows))
        if a.multidisciplinary_check:
            direct_reports[name]=asyncio.run(observe(cpu,adapters))
        save_file({n:p.detach().cpu().contiguous() for n,p in adapters.items()},
                  str(a.output/(name+".safetensors")),metadata={"model":MODEL,"revision":REVISION,"rank":str(RANK),"alpha":str(ALPHA)})
    if training["control"]["optimizer_steps"]!=training["targeted"]["optimizer_steps"]:raise RuntimeError("Step mismatch")
    result=summarize(shared,reports["control"],reports["targeted"],suites)
    retention={k:compare_retention(retention_reference,v,retention_rows) for k,v in retention_reports.items()}
    result["checks"]["targeted_retention"]=retention["targeted"]["retention_passed"]
    result["checks"]["retention_not_worse_than_control"]=retention["targeted"]["after_correct"]>=retention["control"]["after_correct"]
    direct=None
    if a.multidisciplinary_check:
        direct=compare_direct(direct_reports["shared"],direct_reports["control"],direct_reports["targeted"])
        result["checks"]["multidisciplinary"]=direct["multidisciplinary_pilot_passed"]
    result["targeted_pilot_passed"]=all(result["checks"].values())
    data={"training_observations":observations,"multidisciplinary":direct,"direct_reports":direct_reports,"retention":retention,"retention_reference":retention_reference,"retention_reports":retention_reports,"model":MODEL,"revision":REVISION,"corpus":manifest,"initial":initial,"selection":selection,
          "training":training,"shared":shared,"reports":reports,"result":result}
    (a.output/"report.json").write_text(json.dumps(data,indent=2),encoding="utf-8")
    print(json.dumps(result,indent=2))
    return 0 if result["targeted_pilot_passed"] else 1

if __name__=="__main__":raise SystemExit(main())
