"""V7 stage 03: gradient forensics and future update telemetry. Never trains."""
import argparse
import hashlib
import json
import math
import zipfile
from pathlib import Path
from statistics import mean,median
from .sapiens_curriculum import digest
from .sapiens_v6_experiment import audit_step,CLIP_NORM,STEPS
from .sapiens_v6_reinforced import reinforced_plan
from .sapiens_v7_audit import ARCHIVE_SHA,analyze_archive,ARMS

def distribution(values):
    if not values or any(type(v) not in (float,int) or not math.isfinite(v) or v<0 for v in values):
        raise ValueError("Invalid measurements")
    return {"count":len(values),"minimum":min(values),"median":median(values),
            "maximum":max(values),"mean":mean(values)}

def summarize(arm,entries,records):
    if len(entries)!=STEPS or len(records)!=STEPS:raise ValueError("Incomplete gradient history")
    before=[];after=[];ratios=[];anchor=[];corrective=[];blocks=[]
    for entry,record in zip(entries,records):
        audit_step(arm,entry,record)
        b=record["gradient_norm_before"];c=record["gradient_norm_after"]
        before.append(b);after.append(c);ratios.append(c/b if b else 1.)
        for row,nll in zip(entry["batch"],record["positive_nll"]):
            (corrective if row["source"]=="corrective" else anchor).append(nll)
    if len(anchor)!=48 or len(corrective)!=48:raise ValueError("Unexpected source exposure")
    for i in range(0,STEPS,8):
        blocks.append({"step":i+8,"raw_norm":distribution(before[i:i+8]),
                       "clipped_steps":sum(x>CLIP_NORM for x in before[i:i+8]),
                       "mean_norm_ratio":mean(ratios[i:i+8])})
    return {"raw_norm":distribution(before),"clipped_norm":distribution(after),
            "clipped_steps":sum(x>CLIP_NORM for x in before),"mean_norm_ratio":mean(ratios),
            "anchor_nll":distribution(anchor),"corrective_nll":distribution(corrective),"blocks":blocks}

def analyze(path,v3,diagnostic):
    prior=analyze_archive(path,v3,diagnostic)
    raw=path.read_bytes()
    if hashlib.sha256(raw).hexdigest()!=ARCHIVE_SHA:raise ValueError("Archive changed")
    entries=reinforced_plan()["entries"]
    import io
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        trials={a:json.loads(z.read("r2-candidate/"+a+"/trial.json")) for a in ARMS}
    summaries={a:summarize(a,entries,t["steps"]) for a,t in trials.items()}
    x,y=(trials[a]["steps"] for a in ARMS)
    return {"source_archive_sha256":ARCHIVE_SHA,"source_audit_sha256":digest(prior),
            "gradient_clip_norm":CLIP_NORM,"arms":summaries,
            "paired_mean_absolute_raw_norm_difference":mean(abs(u["gradient_norm_before"]-v["gradient_norm_before"]) for u,v in zip(x,y)),
            "observed_clipping_is_not_learning_rate_scaling":True,
            "individual_gradient_vectors_available":False,"optimizer_moments_available":False,
            "parameter_update_norm_available":False,"causal_clipping_failure_proven":False,
            "training_performed":False,"automatic_promotion":False}

def validate_update_evidence(record):
    """Contract for future real telemetry; zero updates and invalid fields fail closed."""
    fields=("parameter_norm_before","parameter_delta_norm","gradient_norm_before","gradient_norm_after")
    if not isinstance(record,dict) or any(type(record.get(k)) not in (int,float) or not math.isfinite(record[k]) or record[k]<0 for k in fields):
        raise ValueError("Invalid update telemetry")
    if record["parameter_norm_before"]<=0 or record["parameter_delta_norm"]<=0:
        raise ValueError("Zero parameter state or update")
    if not math.isclose(record["gradient_norm_after"],min(record["gradient_norm_before"],CLIP_NORM),rel_tol=1e-4,abs_tol=1e-5):
        raise ValueError("Clipping mismatch")
    ratio=record["parameter_delta_norm"]/record["parameter_norm_before"]
    if not math.isfinite(ratio) or ratio<=0:raise ValueError("Invalid relative update")
    return {"relative_update_norm":ratio,"observed_update":True,"causal_gain_proven":False}

def measure_delta(torch,before,after):
    """Pure tensor measurement for a future runner; never calls backward or step."""
    if not before or set(before)!=set(after):raise ValueError("Tensor set mismatch")
    n=0.;d=0.
    with torch.no_grad():
        for k,x in before.items():
            y=after[k]
            if x.shape!=y.shape or x.dtype!=y.dtype or not bool(x.isfinite().all()) or not bool(y.isfinite().all()):
                raise ValueError("Invalid tensor state")
            u=x.detach().to(device="cpu",dtype=torch.float64)
            v=y.detach().to(device="cpu",dtype=torch.float64)
            n+=float((u*u).sum());delta=v-u;d+=float((delta*delta).sum())
    if not math.isfinite(n) or not math.isfinite(d):raise ValueError("Nonfinite update magnitude")
    return {"parameter_norm_before":math.sqrt(n),"parameter_delta_norm":math.sqrt(d)}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ("archive","v3","diagnostic"):p.add_argument("--"+k,type=Path,required=True)
    a=p.parse_args();print(json.dumps(analyze(a.archive,a.v3,a.diagnostic),indent=2,allow_nan=False))
if __name__=="__main__":main()
