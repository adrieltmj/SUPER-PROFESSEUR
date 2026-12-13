"""Offline analysis of the actual 7B diagnostic before any LoRA decision.

Both original metrics remain fixed. The reserved subset is reported separately
and is never used to select training examples. No model loading or training.
"""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
from .logos_omega_gpu_diagnostic import MODEL,REVISION,MAX_OUTPUT,gate
from .logos_omega_pretrained_pilot import partitions
from .logos_omega_foundation import digest,parse,expected
from .logos_omega_rescore import tolerant
from .logos_omega_system import select

MAX_BYTES=1024*1024
BUDGET=72

def read(path):
    p=Path(path)
    if p.is_symlink() or not p.is_file() or not 1<=p.stat().st_size<=MAX_BYTES:
        raise ValueError("Invalid evidence file")
    data=p.read_bytes()
    if len(data)>MAX_BYTES:raise ValueError("Evidence too large")
    return data,hashlib.sha256(data).hexdigest()

def analyze(records,report):
    groups=partitions()
    if (report.get("model"),report.get("revision"),report.get("protocol"),report.get("max_output_tokens"))!=(MODEL,REVISION,"omega-gpu-384-v1",MAX_OUTPUT):
        raise ValueError("Diagnostic identity mismatch")
    if report.get("partition_sha256")!=digest(groups) or report.get("training_performed") is not False or report.get("device")!="cuda":
        raise ValueError("Diagnostic provenance mismatch")
    lookup={(part,r["id"]):r for part,rows in groups.items() for r in rows}
    seen=set();results={p:[] for p in groups}
    for rec in records:
        if type(rec) is not dict:raise ValueError("Invalid evidence record")
        key=(rec.get("partition"),rec.get("id"))
        if key not in lookup or key in seen:raise ValueError("Unexpected or duplicate prediction")
        seen.add(key);row=lookup[key]
        raw=rec.get("raw");n=rec.get("generated_tokens");cap=rec.get("hit_token_cap")
        if type(raw) is not str or len(raw)>16384 or type(n) is not int or not 0<=n<=MAX_OUTPUT or type(cap) is not bool or cap!=(n==MAX_OUTPUT):
            raise ValueError("Invalid raw prediction metadata")
        target=expected(row["domain"],row["parameters"])
        strict=parse(raw,row["domain"]);relaxed=tolerant(raw,row["domain"])
        s=strict==target;t=relaxed==target
        category=("both_correct" if s and t else "strict_only_correct" if s else
                  "notation_only_mismatch" if t else "empty" if not raw.strip() else
                  "unparsed" if strict is None and relaxed is None else "parsed_incorrect")
        results[key[0]].append({"id":key[1],"domain":row["domain"],"language":row["language"],
                                "strict_correct":s,"tolerant_correct":t,"category":category,
                                "hit_token_cap":cap})
    if seen!=set(lookup):raise ValueError("Incomplete diagnostic evidence")
    summary={}
    for part,rows in results.items():
        metrics={"total":len(rows),"strict_correct":sum(r["strict_correct"] for r in rows),
                 "tolerant_correct":sum(r["tolerant_correct"] for r in rows)}
        if report.get("metrics",{}).get(part)!=metrics:raise ValueError("Archived scores do not match raw predictions")
        caps=sum(r["hit_token_cap"] for r in rows)
        if report.get("token_cap_hits",{}).get(part)!=caps:raise ValueError("Token cap count mismatch")
        summary[part]={"metrics":metrics,"categories":dict(Counter(r["category"] for r in rows)),"token_cap_hits":caps,"cases":rows}
    eligible=gate({p:v["metrics"] for p,v in summary.items()})
    if report.get("eligible_for_pilot_review") is not eligible:raise ValueError("Archived gate mismatch")
    return {"model":MODEL,"revision":REVISION,"partitions":summary,
            "original_gate_passed":eligible,"requires_owner_review":not eligible,
            "training_authorized":False,"external_validation":False,"automatic_promotion":False}

def prepare(records,report):
    review=analyze(records,report)
    # Public diagnostic subset only, never reserved outcomes or audit.
    raw={r["id"]:r["raw"] for r in records if r["partition"]=="diagnostic"}
    selection=select(raw,budget=BUDGET)
    return {"review":review,"proposed_recipe":{"examples":BUDGET,"epochs":1,"rank":8,
            "learning_rate":0.0001,"token_budget":32768,"training_performed":False,
            "requires_tokenizer_preflight":True},"selection":selection,
            "reserved_used_for_selection":False,"audit_used_for_selection":False,
            "ready_to_train":False}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--predictions",type=Path,required=True)
    p.add_argument("--report",type=Path,required=True)
    p.add_argument("--output",type=Path,required=True)
    a=p.parse_args()
    raw,rsha=read(a.predictions);rep,psha=read(a.report)
    result=prepare([json.loads(l) for l in raw.splitlines() if l.strip()],json.loads(rep))
    result["source_sha256"]={"predictions":rsha,"report":psha}
    with a.output.open("x",encoding="utf-8") as f:json.dump(result,f,ensure_ascii=False,indent=2)
    print(json.dumps(result["review"],ensure_ascii=False,indent=2))

if __name__=="__main__":main()
