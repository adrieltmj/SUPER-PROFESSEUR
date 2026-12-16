"""V7: pinned R2 evidence review; no model loading or training."""
import argparse
import hashlib
import io
import json
import math
import zipfile
from collections import Counter
from statistics import mean
from pathlib import Path
from .sapiens_curriculum import digest
from .sapiens_v6_error_audit import tensor_fingerprints
from .sapiens_v6_experiment import compare_trials
from .sapiens_v6_r1_approval import PLAN_SHA,REPORT_SHA,V3_SHA,verified_preflight
from .sapiens_v5_qualification import verified_members
from .sapiens_v6_diagnostic_review import analyze_methods

ARCHIVE_SHA="e6d8b7c31635cab9b0aa3b692c43e9f6cdc49d2c19cc7e1294a940df11886b43"
COMPARISON_SHA="7fbdc2bedfa3a7254b778dde57e078f2d3e17af56ad720405dc6da24efc8cad4"
ARMS=("supervised","contrastive")

def analyze_archive(path,v3,diagnostic):
    prior=verified_preflight(diagnostic,v3,PLAN_SHA,REPORT_SHA)
    if not path.is_file() or path.stat().st_size>12_000_000:raise ValueError("Invalid R2 archive size")
    raw=path.read_bytes()
    if hashlib.sha256(raw).hexdigest()!=ARCHIVE_SHA:raise ValueError("Wrong R2 archive")
    reference=tensor_fingerprints(verified_members(v3,V3_SHA,("adapter.safetensors",))["adapter.safetensors"])
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        names=z.namelist()
        if len(names)!=73 or len(set(names))!=len(names) or any(x.file_size>8_000_000 for x in z.infolist()) or z.testzip() is not None:
            raise ValueError("Invalid archive members")
        def read(name):return json.loads(z.read("r2-candidate/"+name))
        comparison=read("comparison.json")
        trials={a:read(a+"/trial.json") for a in ARMS}
        if digest(comparison)!=COMPARISON_SHA or compare_trials(trials,prior["base_sha256"],comparison["total_elapsed_seconds"],"reinforced")!=comparison:
            raise ValueError("R2 replay mismatch")
        receipt=read("verified-candidate.json")
        if receipt["comparison_sha256"]!=COMPARISON_SHA or receipt["optimizer_steps"]!={a:24 for a in ARMS} or receipt["release_ready"] is not False or receipt["automatic_promotion"] is not False:
            raise ValueError("Wrong verification receipt")
        snapshots=sorted(n for n in names if n.endswith(".safetensors"))
        if len(reference)!=120 or len(snapshots)!=5 or any(tensor_fingerprints(z.read(n))!=reference for n in snapshots):
            raise ValueError("Actual tensor mismatch")
        result={}
        for arm,t in trials.items():
            if len(t["steps"])!=24:raise ValueError("Wrong exposure")
            for s in t["steps"]:
                if read(arm+f"/step-{s['step']:03d}.json")!=s:raise ValueError("Step journal mismatch")
            for ck in t["checkpoints"]:
                if read(arm+f"/checkpoint-{ck['step']:03d}.json")!=ck:raise ValueError("Checkpoint journal mismatch")
            start=t["checkpoints"][0];h=comparison["arms"][arm]["retention"]["history"]
            if digest([start["development"],start["methods"]])!=prior["baseline_observations_sha256"]:raise ValueError("Wrong baseline")
            blocks=[]
            for ck,event in zip(t["checkpoints"][1:],h[1:]):
                step=ck["step"];b=t["steps"][step-8:step]
                changed={}
                for k in ("development","methods"):
                    x=start[k]["records"];y=ck[k]["records"]
                    if [r["id"] for r in x]!=[r["id"] for r in y]:raise ValueError("Observation order changed")
                    changed[k]=sum(u["output"]!=v["output"] for u,v in zip(x,y))
                blocks.append({"step":step,"changed_outputs":changed,"development":event["development"],
                    "methods":analyze_methods(ck["methods"],ck["adapter_sha256"]),
                    "gains":len(event["gained"]),"losses":len(event["baseline_lost"]),
                    "restored":event["restore_required"],"optimizer_reset":event["reset_optimizer"],
                    "mean_nll":mean(x for s in b for x in s["positive_nll"]),
                    "mean_objective":mean(s["loss"] for s in b),
                    "clipped_steps":sum(s["gradient_norm_before"]>1 for s in b),
                    "maximum_raw_gradient_norm":max(s["gradient_norm_before"] for s in b)})
            result[arm]={"steps":24,"blocks":blocks,"selected_step":comparison["arms"][arm]["retention"]["selected_step"],
                "elapsed_seconds":t["elapsed_seconds"],"mean_nll":mean(x for s in t["steps"] for x in s["positive_nll"])}
        same=all(all([r["output"] for r in x[k]["records"]]==[r["output"] for r in y[k]["records"]] for k in ("development","methods")) for x,y in zip(trials[ARMS[0]]["checkpoints"],trials[ARMS[1]]["checkpoints"]))
        return {"archive_sha256":ARCHIVE_SHA,"comparison_sha256":COMPARISON_SHA,"members":len(names),
            "verified_snapshots":len(snapshots),"tensors_per_snapshot":len(reference),"adapter_parameters":sum(math.prod(v[1]) for v in reference.values()),
            "arms":result,"identical_outputs_between_arms":same,"matched_exposure":True,
            "maximum_uninterrupted_updates":8,"total_optimizer_steps":48,
            "total_elapsed_seconds":comparison["total_elapsed_seconds"],"capacity_limit_proven":False,
            "accumulation_benefit_proven":False,"final_holdout_scored":False,"training_performed":False,"release_ready":False}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for key in ("archive","v3","diagnostic"):p.add_argument("--"+key,type=Path,required=True)
    a=p.parse_args();print(json.dumps(analyze_archive(a.archive,a.v3,a.diagnostic),indent=2,allow_nan=False))
if __name__=="__main__":main()
