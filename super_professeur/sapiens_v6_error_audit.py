"""V6 stage 01: read-only audit of the pinned real V5 experiment."""
import argparse
import hashlib
import json
import struct
import tempfile
from collections import Counter,defaultdict
from pathlib import Path
from statistics import mean
from .sapiens_curriculum import digest
from .sapiens_independent import read
from .sapiens_v4_selection import grade
from .sapiens_v5_error_audit import transitions
from .sapiens_v5_qualification import verified_members,replay
from .sapiens_v5_runner import unpack_source,batch_keys,feedback_rows
from .sapiens_v5_adaptive import correct,tier
from .sapiens_v5_retention import anchors
from .sapiens_v5_generalization import corrective_corpus

V5_SHA="d8a4b1f98f8b8c3bbca3ecf8db6b5cf4799702762fbb243af6e2b53f145db46d"
NAMES=("training.json","preflight.json","tokenizer.json","adapter.safetensors",
       "checkpoint-000.safetensors","preflight-adapter.safetensors",
       "development-000.json","development-046.json","development-092.json",
       "batches-1.json","batches-2.json","feedback-1.json","feedback-2.json")

def tensor_fingerprints(raw):
    """Compare actual tensor bytes without loading a model or importing torch."""
    if len(raw)<8:raise ValueError("Invalid tensor file")
    n=struct.unpack("<Q",raw[:8])[0]
    if not 2<=n<=1_000_000 or n>len(raw)-8:raise ValueError("Invalid header")
    header=json.loads(raw[8:8+n]);data=raw[8+n:]
    out={};spans=[]
    for key,v in header.items():
        if key=="__metadata__":continue
        if not isinstance(v,dict) or v.get("dtype") not in ("F32","F16","BF16"):raise ValueError("Unsupported tensor")
        shape=v["shape"]
        if not isinstance(shape,list) or any(type(x) is not int or x<=0 for x in shape):raise ValueError("Invalid tensor shape")
        start,end=v["data_offsets"]
        import math
        if type(start) is not int or type(end) is not int or not 0<=start<end<=len(data) or end-start!=math.prod(shape)*(4 if v["dtype"]=="F32" else 2):raise ValueError("Invalid tensor span")
        spans.append((start,end));out[key]=(v["dtype"],shape,hashlib.sha256(data[start:end]).hexdigest())
    cursor=0
    for start,end in sorted(spans):
        if start!=cursor:raise ValueError("Overlapping or missing tensor data")
        cursor=end
    if not out or cursor!=len(data):raise ValueError("Incomplete tensors")
    return out

def concentration(outputs):
    if not outputs or any(not isinstance(x,str) or not x.strip() for x in outputs):raise ValueError("Invalid outputs")
    counts=Counter(x.strip() for x in outputs)
    top,count=sorted(counts.items(),key=lambda pair:(-pair[1],pair[0]))[0]
    return {"total":len(outputs),"distinct":len(counts),"top_output":top,"top_count":count,
            "multiplication_only_count":counts["N1*N2"]}

def buckets(rows,records,grades,*,development):
    results=defaultdict(Counter)
    if len(rows)!=len(records):raise ValueError("Incomplete paired rows")
    for r,o in zip(rows,records):
        if r["id"]!=o["id"] or o.get("completed") is not True:raise ValueError("Wrong observation")
        key=(r["stratum"] if development else r["family"],r["language"],r["kind"])
        c=results[key];c["total"]+=1;c["correct"]+=int(grades[r["id"]])
        expected=r.get("expected",r.get("chosen")) if development else r["chosen"]
        if expected=="UNKNOWN":
            c["unknown_total"]+=1;c["unknown_correct"]+=int(o["output"].strip()=="UNKNOWN")
    return [{"domain":k[0],"language":k[1],"kind":k[2],
             **{name:v[name] for name in ("total","correct","unknown_total","unknown_correct")}} for k,v in sorted(results.items())]

def tier_counts(rows):
    """JSON-stable difficulty histogram; only canonical tier keys 0, 1, 2."""
    counts=Counter()
    for row in rows:
        level=tier(row)
        if type(level) is not int or level not in (0,1,2):raise ValueError("Invalid structural tier")
        counts[str(level)]+=1
    return dict(sorted(counts.items()))

def audit_differences(expected,actual,path="$"):
    """Strict typed comparison, including missing keys and list ordering."""
    if type(expected) is not type(actual):
        return [{"path":path,"kind":"type","expected_type":type(expected).__name__,"actual_type":type(actual).__name__}]
    if isinstance(expected,dict):
        if any(type(k) is not str for k in expected) or any(type(k) is not str for k in actual):
            return [{"path":path,"kind":"noncanonical_key"}]
        differences=[]
        for key in sorted(expected.keys()|actual.keys()):
            child=path+"."+key
            if key not in expected:differences.append({"path":child,"kind":"unexpected"})
            elif key not in actual:differences.append({"path":child,"kind":"missing"})
            else:differences.extend(audit_differences(expected[key],actual[key],child))
        return differences
    if isinstance(expected,list):
        differences=[] if len(expected)==len(actual) else [{"path":path,"kind":"length","expected":len(expected),"actual":len(actual)}]
        for i,(x,y) in enumerate(zip(expected,actual)):
            differences.extend(audit_differences(x,y,f"{path}[{i}]"))
        return differences
    return [] if expected==actual else [{"path":path,"kind":"value"}]

def verify_historical_audit(expected,actual,output):
    """Preserve both audits and exact mismatch paths before any model loading."""
    from .sapiens_v3_runner import write
    differences=audit_differences(expected,actual)
    expected_sha=digest(expected);actual_sha=digest(actual)
    matched=not differences and expected_sha==actual_sha
    write(output/"historical-audit.json",actual)
    write(output/"historical-audit-check.json",{
        "expected_sha256":expected_sha,"actual_sha256":actual_sha,
        "matched":matched,"differences":differences,"training_performed":False})
    if not matched:raise RuntimeError("Historical audit differs from approved diagnostic; inspect historical-audit-check.json")

def audit_experiment(source_archive,v5_archive):
    members=verified_members(v5_archive,V5_SHA,NAMES)
    with tempfile.TemporaryDirectory() as tmp:
        root=Path(tmp);source=root/"source";source.mkdir();trained=root/"trained";trained.mkdir()
        previous,hashes=unpack_source(source_archive,source)
        for name,data in members.items():(trained/name).write_bytes(data)
        report,suites,commits=replay(previous,hashes,trained)
        original=tensor_fingerprints((source/"adapter.safetensors").read_bytes())
        if len(original)!=120:raise ValueError("Unexpected adapter tensor count")
        for name in ("adapter.safetensors","checkpoint-000.safetensors","preflight-adapter.safetensors"):
            if tensor_fingerprints(members[name])!=original:raise ValueError("Actual restored tensor mismatch")
        if report["optimizer_steps"]!=92 or report["selection"]["selected_step"]!=0:raise ValueError("Unexpected experiment")
        rows=suites["development"];baseline=None;development=[]
        for step in (0,46,92):
            raw=read(trained/f"development-{step:03d}.json")
            grades,summary=grade(rows,raw,raw["adapter_sha256"],commits["development"])
            if baseline is None:baseline=grades
            development.append({"step":step,"summary":summary,"paired":transitions(rows,baseline,grades),
                "concentration":concentration([x["output"] for x in raw["records"]]),
                "domains":buckets(rows,raw["records"],grades,development=True)})
        sources={**anchors(),"corrective":corrective_corpus()}
        lookup={(s,r["id"]):r for s,items in sources.items() for r in items}
        seen=set();feedback=[]
        for block in (1,2):
            keys=batch_keys(read(trained/f"batches-{block}.json"),set(lookup),seen)
            seen.update(k for b in keys for k in b)
            fresh=feedback_rows(keys,lookup)
            raw=read(trained/f"feedback-{block}.json")
            grades={r["id"]:correct(r,o["output"]) for r,o in zip(fresh,raw["records"])}
            feedback.append({"block":block,"correct":sum(grades.values()),"total":len(fresh),
                "mean_training_loss":mean(report["losses"][(block-1)*46:block*46]),
                "tier_counts":tier_counts(fresh),
                "domains":buckets(fresh,raw["records"],grades,development=False),
                "concentration":concentration([o["output"] for o in raw["records"]])})
        remaining=[r for r in sources["corrective"] if ("corrective",r["id"]) not in seen]
        return {"source_run":49730448638,"archive_sha256":V5_SHA,"optimizer_steps":92,
                "same_tensor_values_as_v3":True,"compared_tensors":len(original),
                "development":development,"training_feedback":feedback,
                "remaining_corrective":len(remaining),"remaining_tiers":tier_counts(remaining),
                "source_exposures":dict(Counter(s for s,_ in seen)),
                "retained_baseline":True,"final_holdout_evaluated":False,
                "causal_diagnosis_verified":False,"capacity_limit_proven":False,
                "training_performed_by_audit":False,"release_ready":False}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--v3-archive",type=Path,required=True);p.add_argument("--v5-archive",type=Path,required=True)
    a=p.parse_args();print(json.dumps(audit_experiment(a.v3_archive,a.v5_archive),indent=2,allow_nan=False))
if __name__=="__main__":main()
