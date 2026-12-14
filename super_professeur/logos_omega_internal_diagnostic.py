"""Fixed internal 120-case diagnostic; never a G7 independent exam or training set."""
import argparse
import hashlib
import json
from pathlib import Path
import random
from .logos_omega_data import dataset,protected_keys,problem_key,draw,worked,recompute
from .logos_omega_foundation import DOMAINS,LANGS,digest,parse,wilson
from .logos_omega_reasoning import solve

SEED=2026121407
MODE="internal_diagnostic"
CASES=120

def diagnostic_rows(excluded=None):
    excluded=set(excluded) if excluded is not None else protected_keys()|{r["canonical_problem_id"] for r in dataset()}
    rng=random.Random(SEED)
    rows=[]
    for i in range(10):
        for d in DOMAINS:
            for l in LANGS:
                for _ in range(30000):
                    p=draw(d,1+i%3,rng)
                    if p is None:continue
                    key=problem_key(d,p)
                    if key not in excluded:break
                else:raise RuntimeError("Diagnostic uniqueness budget exhausted")
                excluded.add(key)
                p=[str(x) for x in p]
                q,_,answer=worked(d,p,l)
                if answer!=recompute({"topic":d,"parameters":p}) or answer!=solve(d,p)["answer"]:
                    raise ValueError("Diagnostic arithmetic mismatch")
                q+=(" Réponds uniquement par la valeur exacte avec son unité si nécessaire." if l=="fr" else
                    " Reply only with the exact value and its unit if required.")
                row={"domain":d,"language":l,"parameters":p,"prompt":q}
                row["id"]=digest(row)
                rows.append(row)
    return rows

def transport(rows):
    return [{"id":r["id"],"prompt":r["prompt"]} for r in rows]

def validate_transport(rows):
    if rows!=transport(diagnostic_rows()):
        raise ValueError("Expected exact fixed internal diagnostic")
    return {"cases":CASES,"question_sha256":digest(rows)}

def prepare(root):
    rows=diagnostic_rows()
    root=Path(root);root.mkdir(mode=0o700,exist_ok=False)
    data=json.dumps(transport(rows),sort_keys=True,ensure_ascii=False,separators=(",",":")).encode("utf-8")
    with (root/"inference.json").open("xb") as f:f.write(data)
    report={"mode":MODE,"cases":CASES,"question_file_sha256":hashlib.sha256(data).hexdigest(),
            "private_rows_digest":digest(rows),"external_gate_passed":False,"training_performed":False}
    with (root/"manifest.json").open("x",encoding="utf-8") as f:json.dump(report,f,indent=2)
    return report

def score(before,after):
    rows=diagnostic_rows()
    ids={r["id"] for r in rows}
    for m in (before,after):
        if type(m) is not dict or set(m)!=ids or any(type(v) is not str or len(v)>4096 for v in m.values()):
            raise ValueError("Complete diagnostic prediction coverage required")
    cells={d+":"+l:{"total":10,"before":0,"after":0,"lost":0,"gained":0} for d in DOMAINS for l in LANGS}
    for r in rows:
        d=r["domain"];ident=r["id"]
        target=parse(recompute({"topic":d,"parameters":r["parameters"]}),d)
        if target is None:raise ValueError("Invalid diagnostic answer")
        b=parse(before[ident],d)==target
        a=parse(after[ident],d)==target
        c=cells[d+":"+r["language"]]
        c["before"]+=int(b);c["after"]+=int(a)
        c["lost"]+=int(b and not a);c["gained"]+=int(a and not b)
    b=sum(c["before"] for c in cells.values());a=sum(c["after"] for c in cells.values())
    lost=sum(c["lost"] for c in cells.values())
    for c in cells.values():
        c["after_wilson_95"]=wilson(c["after"],10)
    return {"mode":MODE,"cases":CASES,"cells":cells,"before":b,"after":a,"lost":lost,
            "gained":sum(c["gained"] for c in cells.values()),"retention":(b-lost)/b if b else None,
            "external_gate_passed":False,"automatic_promotion":False}

def audit_answer(raw,domain,target):
    """Secondary reading of archived outputs, not a new acceptance metric."""
    from .logos_omega_rescore import tolerant
    strict=parse(raw,domain)
    relaxed=tolerant(raw,domain)
    if strict==target:
        label="strict_correct"
    elif strict is not None and relaxed is not None and strict!=relaxed:
        label="parser_disagreement"
    elif strict is None and relaxed==target:
        label="format_recoverable"
    elif strict is not None or relaxed is not None:
        label="wrong_parsed_value"
    elif not raw.strip():
        label="empty"
    else:
        label="unresolved"
    return {"category":label,"strict_correct":strict==target,
            "tolerant_correct":relaxed==target,
            "strict_value":str(strict) if strict is not None else None,
            "tolerant_value":str(relaxed) if relaxed is not None else None,
            "parser_disagreement":strict is not None and relaxed is not None and strict!=relaxed}

def audit_predictions(before,after):
    """Keep strict scores unchanged and preserve each failed raw answer for local review."""
    strict=score(before,after)
    categories=("strict_correct","format_recoverable","wrong_parsed_value","parser_disagreement","empty","unresolved")
    def counts():
        return {**{k:0 for k in categories},"tolerant_correct":0,"total":0}
    models={m:counts() for m in ("base","candidate")}
    cells={d+":"+l:{m:counts() for m in models} for d in DOMAINS for l in LANGS}
    failures=[]
    for r in diagnostic_rows():
        d=r["domain"];ident=r["id"];cell=d+":"+r["language"]
        answer=recompute({"topic":d,"parameters":r["parameters"]})
        target=parse(answer,d)
        if target is None:raise ValueError("Invalid reference answer")
        detail={}
        for name,predictions in (("base",before),("candidate",after)):
            raw=predictions[ident]
            evidence=audit_answer(raw,d,target)
            for group in (models[name],cells[cell][name]):
                group[evidence["category"]]+=1
                group["tolerant_correct"]+=int(evidence["tolerant_correct"])
                group["total"]+=1
            detail[name]={**evidence,"raw":raw}
        if not detail["candidate"]["strict_correct"] or not detail["base"]["strict_correct"]:
            failures.append({"id":ident,"domain":d,"language":r["language"],
                             "prompt":r["prompt"],"expected":answer,**detail})
    if models["base"]["strict_correct"]!=strict["before"] or models["candidate"]["strict_correct"]!=strict["after"]:
        raise RuntimeError("Strict score changed")
    return {"protocol":"omega-internal-error-audit-v1","mode":MODE,"cases":CASES,
            "strict":strict,"models":models,"cells":cells,"review_cases":failures,
            "causes_independently_verified":False,"external_gate_passed":False,
            "automatic_promotion":False}

def load_verified_result(root,report_sha256):
    from .logos_omega_examiner import read_committed
    from .logos_omega_gpu_exam import BASE_SHA
    from .logos_v3_provider import MANIFEST_SHA,ADAPTER_SHA
    root=Path(root)
    report=read_committed(root/"report.json",report_sha256)
    rows=transport(diagnostic_rows())
    sha=hashlib.sha256(json.dumps(rows,sort_keys=True,ensure_ascii=False,separators=(",",":")).encode("utf-8")).hexdigest()
    expected={"mode":MODE,"cases":CASES,"total_cases":CASES,"offset":0,"end":CASES,"question_file_sha256":sha,"inference_questions_digest":digest(rows),"base_parameter_sha256":BASE_SHA,"adapter_manifest_sha256":MANIFEST_SHA,"adapter_parameter_sha256":ADAPTER_SHA}
    if type(report) is not dict or any(report.get(k)!=v for k,v in expected.items()) or any(report.get(k) is not False for k in ("training_performed","answer_key_loaded","external_validation","automatic_promotion")):
        raise ValueError("Invalid full diagnostic report")
    before=read_committed(root/"base.json",report.get("base_predictions_sha256"))
    after=read_committed(root/"candidate.json",report.get("candidate_predictions_sha256"))
    return before,after

def main():
    import sys
    if len(sys.argv)>1 and sys.argv[1] in ("score","audit"):
        mode=sys.argv[1]
        p=argparse.ArgumentParser(description="Review complete internal diagnostic; never certify G7")
        p.add_argument("--result",required=True,type=Path)
        p.add_argument("--report-sha256",required=True)
        if mode=="audit":p.add_argument("--output",required=True,type=Path)
        a=p.parse_args(sys.argv[2:])
        before,after=load_verified_result(a.result,a.report_sha256)
        if mode=="score":
            print(json.dumps(score(before,after),indent=2));return
        report=audit_predictions(before,after)
        report["source_report_sha256"]=a.report_sha256
        with a.output.open("x",encoding="utf-8") as f:json.dump(report,f,ensure_ascii=False,indent=2)
        print(json.dumps({k:report[k] for k in ("cases","models","cells","external_gate_passed")},indent=2));return
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--output",required=True,type=Path)
    a=p.parse_args()
    print(json.dumps(prepare(a.output),indent=2))

if __name__=="__main__":main()
