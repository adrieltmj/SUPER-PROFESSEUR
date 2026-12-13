"""Operator-provided evaluation suite; provenance is declared, never inferred."""
import argparse
import hashlib
import json
from pathlib import Path
from .hybrid import answer_question
from .sapiens_proofs import checked_entailment

def evaluate(data,knowledge):
    if not isinstance(data,dict) or set(data)!={"suite","source","cases"}:
        raise ValueError("Invalid suite envelope")
    for key in ("suite","source"):
        if not isinstance(data[key],str) or not data[key].strip() or len(data[key])>300:
            raise ValueError("Suite identifier and source required")
    cases=data["cases"]
    if not isinstance(cases,list) or not 1<=len(cases)<=500:
        raise ValueError("Suite requires 1 to 500 cases")
    seen=set();rows=[]
    for case in cases:
        if not isinstance(case,dict) or set(case)!={"id","kind","input","expected"}:
            raise ValueError("Invalid case envelope")
        ident=case["id"]
        if not isinstance(ident,str) or not ident.strip() or len(ident)>80 or ident in seen:
            raise ValueError("Invalid or duplicate case ID")
        seen.add(ident);kind=case["kind"];inputs=case["input"];expected=case["expected"]
        if kind=="question":
            if not isinstance(inputs,str) or not 1<=len(inputs)<=300 or not isinstance(expected,dict) or set(expected)!={"status","answer"}:
                raise ValueError("Invalid question case")
            result=answer_question(inputs,knowledge)
            actual={k:result[k] for k in ("status","answer")}
        elif kind=="logic":
            if not isinstance(inputs,dict) or set(inputs)!={"premises","conclusion"} or type(expected) is not bool:
                raise ValueError("Invalid logic case")
            result=checked_entailment(**inputs)
            actual=result["entailed"]
        else:raise ValueError("Unsupported case kind")
        # Python treats True == 1; strict JSON comparison prevents this.
        passed=json.dumps(actual,sort_keys=True)==json.dumps(expected,sort_keys=True)
        rows.append({"id":ident,"kind":kind,"passed":passed,"actual":actual,"expected":expected})
    canonical=json.dumps(data,sort_keys=True,separators=(",",":"),ensure_ascii=False).encode()
    return {"suite":data["suite"],"declared_source":data["source"],"suite_sha256":hashlib.sha256(canonical).hexdigest(),
            "passed":sum(r["passed"] for r in rows),"total":len(rows),"cases":rows,
            "independent_provenance_verified":False,"general_intelligence_certified":False}

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("suite",type=Path)
    parser.add_argument("--output",type=Path,required=True)
    args=parser.parse_args()
    if args.suite.stat().st_size>1_000_000:parser.error("Suite exceeds 1 MB")
    data=json.loads(args.suite.read_text(encoding="utf-8"))
    from .config import Settings
    from .storage import Store
    from .knowledge import Knowledge
    s=Store(Settings.from_env().database);s.initialize()
    k=Knowledge(s);k.initialize()
    r=evaluate(data,k)
    args.output.write_text(json.dumps(r,ensure_ascii=False,indent=2),encoding="utf-8")
    print(json.dumps({k:v for k,v in r.items() if k!="cases"},ensure_ascii=False))
    return 0 if r["passed"]==r["total"] else 1

if __name__=="__main__":raise SystemExit(main())
