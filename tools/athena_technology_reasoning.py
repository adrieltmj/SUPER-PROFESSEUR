"""ATHENA V9: local arithmetic audit and multi-step training-only scenarios."""
import argparse
from collections import Counter
from fractions import Fraction as F
from hashlib import sha256
import json
from pathlib import Path
from . import athena_technology_corpus as v8
from .athena_technology_audit import audit
from .athena_technology_reasoning_data import CASES

VERSION = "athena-technology-v9"
PARENT = "188f3286dcc3dbf594d92c0ce1a69a00fb6bdc72"


def _groups(a,b,c,d,e):
    serial = a+b+c+d+e
    parallel = a+max(b+c,d+e)
    return serial,parallel,serial-parallel


def _quorum(a,b):
    q=a//2+1
    return q,a-b,a-b-q


def _amdahl(a,b):
    x=1-F(a,100)+F(a,100*b)
    return x,1/x


def _regression(a,b,c,d,e,f):
    diffs=(d-a,e-b,f-c)
    return F(sum(diffs),len(diffs)),min(diffs),sum(x<0 for x in diffs)


def _temperature(a,*values):
    errors=tuple(abs(x-a) for x in values)
    return F(sum(errors),len(errors)),max(errors),sum(x<=1 for x in errors)


def _calibrate(a,b,c,d,e):
    gain=F(d-c,b-a)
    offset=c-gain*a
    return gain,offset,(e-offset)/gain


def _residuals(a,b,c,d,e,f):
    errors=(d-a,e-b,f-c)
    return F(sum(errors),3),F(sum(map(abs,errors)),3),max(map(abs,errors))


ORACLES = {
    "test-runner-scheduling":_groups,
    "quorum-availability-budget":_quorum,
    "amdahl-measured-model":_amdahl,
    "classification-metric-triple":lambda a,b,c,d:(F(a,a+b),F(a,a+c),F(a+d,a+b+c+d)),
    "low-rank-parameter-budget":lambda a,b,c:(a*b,c*(a+b),F(c*(a+b),a*b)),
    "group-regression-gate":_regression,
    "greenhouse-temperature-tracking":_temperature,
    "greenhouse-task-budget":lambda a,b,c,d:(a-b-c,(a-b-c)//d,(a-b-c)%d),
    "greenhouse-comparison-reliability":lambda a,b,c,d:(b-d,a-d,F(b-a,c)*100),
    "two-point-instrument-calibration":_calibrate,
    "signal-sample-interval":lambda a,b,c:(F(a,b),F(a*c,b)),
    "circuit-prediction-residuals":_residuals,
    "packet-latency-budget":lambda a,b,c,d:(F(a,a+b),F(a+b,c),F(a+b,c)+d),
    "wireless-observed-throughput":lambda a,b,c:(F(a,b),F(a,b*c)),
    "weighted-loss-experiment":lambda a,b,c,d:(F(c+d,a+b),(F(c,a)+F(d,b))/2),
    "audit-remediation-accounting":lambda a,b,c,d:(F(b,a),c-d,F(d,c)),
    "policy-intersection-count":lambda a,b,c:(c,a+b-c,a+b-2*c),
    "defensive-alert-cost-study":lambda a,b,c,d,e,f:(a*e+c*f,b*e+d*f,(a-b)*e+(c-d)*f),
}


def generate():
    prior=v8.generate()
    v8.manifest(prior)
    prior_fps=set(v8.previous_fingerprints())
    families=set()
    for values in prior.values():
        prior_fps.update(r["prompt_fingerprint_sha256"] for r in values)
        families.update(r["family"] for r in values)
    seen_exact=set()
    fingerprint_families={}
    seen_targets=set()
    generated=[]
    supported={t for t in v8.targets() if t.rsplit(":",1)[1] in ("4","5","6")}
    if len(CASES)!=len(supported) or set(ORACLES)!={row[1] for row in CASES}:
        raise ValueError("invalid case inventory")
    for target,family,template,labels,method,variants in CASES:
        if target not in supported or target in seen_targets or family in families or len(variants)!=2:
            raise ValueError("invalid family or target")
        seen_targets.add(target)
        families.add(family)
        for i,(values,reference) in enumerate(variants):
            question=template.format(**dict(zip("abcdef",values)))
            exact=sha256(question.encode("utf8")).hexdigest()
            fp=v8.fingerprint(question)
            if exact in seen_exact or fp in prior_fps or (fp in fingerprint_families and fingerprint_families[fp]!=family):
                raise ValueError("prompt collision across families or prior corpus")
            seen_exact.add(exact)
            fingerprint_families[fp]=family
            computed=tuple(map(F,ORACLES[family](*values)))
            checked=tuple(map(F,reference))
            if computed!=checked or len(labels)!=len(checked) or len(set(labels))!=len(labels):
                raise ValueError("arithmetic discrepancy: "+family)
            expected=[{"quantity":label,"value":str(value)} for label,value in zip(labels,checked)]
            answer=method+"\nRésultats : "+" ; ".join(f'{label} = {value}' for label,value in zip(labels,checked))+"."
            row={"target":target,"family":family,"variant":i,"split":"train","language":"fr",
                 "prompt_fingerprint_sha256":fp,"prompt_exact_sha256":exact,
                 "origin":{"type":"original_synthetic","version":VERSION,"parent":PARENT,
                           "independent_reviewed":False},
                 "expected":expected,"local_arithmetic_checked":True,
                 "messages":[{"role":"system","content":v8.SYSTEM},{"role":"user","content":question},
                             {"role":"assistant","content":answer}]}
            generated.append({"id":v8.digest(row),**row})
    if seen_targets!=supported or len(generated)!=36:
        raise ValueError("incomplete reasoning coverage")
    return {"train":prior["train"]+generated,"validation":prior["validation"]}


def manifest(rows):
    if rows!=generate():
        raise ValueError("noncanonical V9 corpus")
    a=audit()
    return {"version":VERSION,"parent":PARENT,"targets":len(v8.targets()),
            "new_advanced_targets":18,"new_families":18,"new_training_rows":36,
            "v8_locally_checked_rows":a["locally_checked_rows"],"v8_reference_checks":a["checks"],
            "splits":{s:{"rows":len(v),"families":len({r["family"] for r in v}),
                         "sha256":sha256(v8.payload(v)).hexdigest()} for s,v in rows.items()},
            "final_holdout":"external_not_supplied","independent_reviewed":False,
            "semantic_contamination_checked":False,"training_authorized":False,
            "mastery_certified":False}


def audit_holdout_commitments(commitments):
    result=v8.audit_holdout_commitments(commitments)
    new=generate()["train"][72:]
    families={r["family"] for r in new}
    fps={r["prompt_fingerprint_sha256"] for r in new}
    if any(r["family"] in families or r["prompt_fingerprint_sha256"] in fps for r in commitments):
        raise ValueError("overlap with V9 training-only families")
    return result


def export(path,split):
    if split not in v8.SPLITS:
        raise ValueError("only train or development validation")
    rows=generate()
    summary=manifest(rows)
    path=Path(path)
    path.mkdir(mode=0o700,parents=True,exist_ok=False)
    with (path/(split+".jsonl")).open("xb") as f:
        f.write(v8.payload(rows[split]))
    info={k:v for k,v in summary.items() if k!="splits"}
    info.update(split=split,**summary["splits"][split])
    (path/"manifest.json").write_bytes(v8.canonical(info)+b"\n")
    return info


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--audit-only",action="store_true")
    p.add_argument("--split",choices=v8.SPLITS)
    p.add_argument("--output",type=Path)
    args=p.parse_args()
    if args.audit_only:
        if args.split or args.output:
            p.error("audit-only cannot export")
        report=audit()
    elif args.split and args.output:
        report=export(args.output,args.split)
    else:
        p.error("supply --audit-only or both --split and --output")
    print(json.dumps(report,ensure_ascii=False,indent=2))
