"""Diagnostic-only paired evaluation: never relaxes the production grader or trains on held-out examples."""
import argparse
from collections import Counter
import json
from pathlib import Path
import re
from .science import digest
from .sapiens_unified import build, grade_one
from .sapiens_expanded import grade as grade_expanded
from .sapiens_indexed import inspect
from .sapiens import ReasoningError
from .math_tools import rational

MAX_OUTPUT=8192
FENCE=re.compile(r"\A\x60{3}(?:json|text)?[ \t]*\r?\n([\s\S]*?)\r?\n\x60{3}[ \t]*\Z",re.I)
def strict(row,key,text):
    if row["source"]=="absolute_methods":
        from .sapiens_absolute_corpus import grade
        return grade(row,text)
    return grade_expanded(row,text) if row["source"]=="expanded" else grade_one(row,key,text)

def classify(row,key,output):
    if not isinstance(output,str) or len(output)>MAX_OUTPUT:
        raise ValueError("Invalid recorded output")
    if not output.strip():return "empty"
    if strict(row,key,output):return "correct"
    text=output.strip()
    fenced=FENCE.fullmatch(text)
    # Diagnostic recovery only, never a scored success.
    if fenced:
        text=fenced.group(1).strip()
        if strict(row,key,text):return "wrapper_only"
    if text=="UNSUPPORTED":return "abstention"
    if row["source"]=="indexed":
        try:result=inspect(text,key["question"])
        except (ReasoningError,ValueError,TypeError,RecursionError):return "invalid_expression"
        if result["status"]!="candidate":return "unresolved_expression"
        return "wrong_expression_result"
    try:value=json.loads(text)
    except (ValueError,RecursionError):return "invalid_json"
    if not isinstance(value,dict):return "wrong_schema"
    target=json.loads(row["completion"])
    if set(value)!=set(target):return "wrong_schema"
    if row["source"] in ("universal","expanded"):
        if value["unit"]!=target["unit"]:return "wrong_unit"
        try:rational(value["answer"])
        except (ValueError,TypeError,RecursionError):return "invalid_number"
        return "wrong_answer"
    if row["source"] in ("advanced","absolute_methods"):
        steps=value["steps"];expected=target["steps"]
        if not isinstance(steps,list) or len(steps)!=len(expected):return "wrong_schema"
        for x,y in zip(steps,expected):
            if not isinstance(x,dict) or set(x)!=set(y) or x["key"]!=y["key"]:return "wrong_schema"
            if x["unit"]!=y["unit"]:return "wrong_unit"
            try:rational(x["answer"])
            except (ValueError,TypeError,RecursionError):return "invalid_number"
        return "wrong_answer"
    return "rejected_structured_answer"

def report(heldout,before,after,*,absolute=False):
    if not isinstance(heldout,dict) or set(heldout)!={"validation","transfer"} or not isinstance(before,dict) or not isinstance(after,dict) or set(before)!=set(heldout) or set(after)!=set(heldout):raise ValueError("Both paired evaluation splits required")
    _,keys,_=build()
    from .sapiens_supremacy import combined
    if absolute:
        from .sapiens_absolute_admission import corpus
        rows,manifest=corpus()
    else:rows,manifest=combined()
    result={};seen=set()
    for split,items in heldout.items():
        canonical={r["id"]:r for r in rows[split]}
        if not isinstance(items,list) or not 1<=len(items)<=len(canonical):raise ValueError("Invalid evaluation cohort")
        ids=[r["id"] for r in items]
        if len(set(ids))!=len(ids) or seen.intersection(ids) or any(canonical.get(r["id"])!=r for r in items):raise ValueError("Noncanonical evaluation cohort")
        seen.update(ids)
        for phase in (before,after):
            if not isinstance(phase[split],dict) or set(phase[split])!=set(ids):raise ValueError("Unpaired evaluation outputs")
        groups={};transitions=Counter();records=[]
        for r in items:
            ident=r["id"];key=keys.get(ident)
            b=classify(r,key,before[split][ident]);c=classify(r,key,after[split][ident])
            group=groups.setdefault(r["source"],{"before":Counter(),"after":Counter()})
            group["before"][b]+=1;group["after"][c]+=1
            transitions[b+" -> "+c]+=1
            records.append({"id":ident,"source":r["source"],"family":r["family"],"language":r["language"],"before":b,"after":c})
        result[split]={"total":len(items),"strict_before":sum(r["before"]=="correct" for r in records),"strict_after":sum(r["after"]=="correct" for r in records),"by_source":{k:{p:dict(v) for p,v in g.items()} for k,g in groups.items()},"transitions":dict(transitions),"records":records}
    data={"schema":"sapiens-absolute-diagnostics-v1","corpus_sha256":manifest["corpus_sha256"],"cohort_sha256":digest(heldout),
          "outputs_sha256":digest({"before":before,"after":after}),"splits":result,"wrapper_recovery_is_not_success":True,
          "failure_categories_are_not_causal_explanations":True,"heldout_eligible_for_training":False,
          "independent_benchmark":False,"promotion_allowed":False}
    return data|{"report_sha256":digest(data)}

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("outputs",type=Path);p.add_argument("--cohort",choices=("pilot","grand"),required=True);p.add_argument("--output",type=Path,required=True)
    a=p.parse_args()
    from .sapiens_multitask_gpu import read_json
    if a.cohort=="pilot":
        from .sapiens_staged_training import curriculum
    else:
        from .sapiens_grand_training import curriculum
    _,_,heldout,_=curriculum()
    raw=read_json(a.outputs,limit=40*1024**2)
    if not isinstance(raw,dict) or set(raw)!={"before","after"}:raise ValueError("Paired output artifact required")
    result=report(heldout,raw["before"],raw["after"])
    with a.output.open("x",encoding="utf-8") as f:json.dump(result,f,ensure_ascii=False,indent=2)
    print(json.dumps({k:{x:v for x,v in r.items() if x!="records"} for k,r in result["splits"].items()},indent=2))
if __name__=="__main__":main()
