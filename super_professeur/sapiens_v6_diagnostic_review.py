"""Read-only V6 diagnostic decomposition and an isolated training bridge proposal."""
import argparse
import json
from collections import Counter,defaultdict
from pathlib import Path
from .sapiens import ReasoningError
from .sapiens_curriculum import digest
from .sapiens_independent import number
from .sapiens_indexed import inspect
from .sapiens_v4_balanced import normalize
from .sapiens_v4_selection import grade
from .sapiens_v5_qualification import verified_members
from .sapiens_v5_retention import anchors,reserved_prompts
from .sapiens_v5_audit import evidence
from .sapiens_v6_methods import prompt_for,grade_method
from .sapiens_v6_repetition import wrong_completion
from .sapiens_v6_curriculum import sources
from .sapiens_v6_experiment import experiment
from .sapiens_v6_retention import probes,method_scores
from .sapiens_v6_runner import validate_preflight,verify_baseline
from .sapiens_v6_error_audit import tensor_fingerprints

ARCHIVE_SHA="1d982bbbd03ea229c2d40eb4bb99c012966d8c277f5826c33026b186d6b1fa4d"
REPORT_SHA="a8d0cdd2271f541bce4283fba4cea9affea81947aee6514ebbd03602c57977e4"

def components(row,output):
    """Do not repair outputs or give strict credit for a reconstructed answer."""
    strict=grade_method(row,output)
    text=output.strip()
    lines=text.splitlines()
    expression=None
    if strict["format_correct"]:
        expression=lines[0][6:].strip()
    elif len(lines)==1:
        expression=text.removeprefix("EXPR: ").strip()
    candidate=False;numeric=False;canonical=False
    if expression:
        try:
            checked=inspect(expression,row["question"])
            candidate=checked.get("status")=="candidate" and checked.get("arithmetic_checked") is True
            if candidate:
                numeric=number(checked["answer"])==number(row["expected"])
                canonical="".join(expression.split())=="".join(row["expression"].split())
        except (ReasoningError,ValueError,TypeError,KeyError,ArithmeticError,RecursionError):
            pass
    if strict["correct"]:category="strict_correct"
    elif not candidate:category="invalid_expression"
    elif not numeric:category="wrong_expression_result"
    elif not strict["format_correct"]:category="numeric_expression_but_missing_format"
    else:category="numeric_expression_but_strict_failure"
    return {"category":category,"strict_correct":strict["correct"],
            "format_correct":strict["format_correct"],"expression_executable":candidate,
            "expression_result_correct":numeric,"canonical_expression":canonical}

def analyze_methods(report,adapter):
    rows=probes()
    _,summary=method_scores(rows,report,adapter)
    counts=Counter();flags=Counter();languages=defaultdict(Counter)
    for row,record in zip(rows,report["records"]):
        result=components(row,record["output"])
        counts[result["category"]]+=1
        languages[row["language"]][result["category"]]+=1
        for k,v in result.items():
            if type(v) is bool:flags[k]+=int(v)
    return {"strict_summary":summary,"categories":dict(counts),
            "component_counts":dict(flags),"languages":{k:dict(v) for k,v in languages.items()},
            "reconstructed_answers_receive_strict_credit":False}

def analyze_archive(path):
    names=("preflight.json","preflight.sha256","development.json","methods.json",
           "baseline.safetensors","perturbation-baseline.safetensors")
    m=verified_members(path,ARCHIVE_SHA,names)
    r=json.loads(m["preflight.json"]);d=json.loads(m["development.json"]);mth=json.loads(m["methods.json"])
    if m["preflight.sha256"].decode().strip()!=REPORT_SHA:raise ValueError("Wrong pinned report")
    validate_preflight(r,digest(experiment()),REPORT_SHA)
    verify_baseline({"development":d,"methods":mth},r["baseline_observations_sha256"])
    if tensor_fingerprints(m["baseline.safetensors"])!=tensor_fingerprints(m["perturbation-baseline.safetensors"]):
        raise ValueError("Different checkpoint tensor values")
    adapter=r["initial_adapter_sha256"];rows=evidence()["development"]
    correct,summary=grade(rows,d,adapter,digest(rows))
    buckets=defaultdict(Counter)
    for row,obs in zip(rows,d["records"]):
        b=buckets[row["stratum"],row["language"]]
        b["total"]+=1;b["correct"]+=int(correct[row["id"]])
        b["critical_failures"]+=int(row["critical"] and not correct[row["id"]])
        if row["expected"]=="UNKNOWN":
            b["unknown_total"]+=1;b["unknown_correct"]+=int(correct[row["id"]])
    return {"report_sha256":REPORT_SHA,"development":summary,
            "strata":[{"stratum":k[0],"language":k[1],**dict(v)} for k,v in sorted(buckets.items())],
            "methods":analyze_methods(mth,adapter),
            "output_concentration":dict(Counter(x["output"].strip() for x in d["records"])),
            "training_performed":False,"final_holdout_scored":False}

def bridge():
    """Candidate only: reformat legacy training arithmetic, not evaluation cases."""
    held=reserved_prompts()|{normalize(r["prompt"]) for rs in evidence().values() for r in rs}
    held_questions={normalize(r["question"]) for rs in evidence().values() for r in rs}
    occupied={normalize(r["prompt"]) for rs in sources().values() for r in rs}
    by=defaultdict(list);seen=set()
    for source,rows in anchors().items():
        if source=="direct_v3":continue
        for r in rows:
            if r["split"]!="train" or "expected" not in r or normalize(r["question"]) in held_questions:continue
            try:
                checked=inspect(r["chosen"],r["question"])
                if checked.get("status")!="candidate" or number(checked["answer"])!=number(r["expected"]):continue
            except (ReasoningError,ValueError,TypeError,KeyError,ArithmeticError,RecursionError):continue
            prompt=prompt_for(r);key=normalize(prompt)
            if key in held or key in occupied or key in seen:continue
            seen.add(key)
            item={"origin":"v6-format-bridge-candidate-1","split":"train","source":source,
                  "source_id":r["id"],"question":r["question"],"family":r["family"],
                  "language":r["language"],"prompt":prompt,"expression":r["chosen"],
                  "expected":str(number(r["expected"]))}
            item["chosen"]="EXPR: "+item["expression"]+"\nANSWER: "+item["expected"]
            if not grade_method(item,item["chosen"])["correct"]:raise ValueError("Invalid bridge")
            # Contrast only verified wrong numerical outcomes from legacy training.
            negative=wrong_completion(item,r.get("rejected"))
            if negative is not None:item["rejected"]=negative
            item["id"]=digest(item)
            by[item["language"]].append(item)
    if set(by)!={"en","fr"}:raise ValueError("Missing bilingual bridge")
    size=min(32,len(by["en"]),len(by["fr"]))
    if size<8:raise ValueError("Insufficient bridge examples")
    rows=[]
    for lang in ("en","fr"):
        # Balance families within each language deterministically.
        pool=sorted(by[lang],key=lambda r:r["id"]);counts=Counter()
        for _ in range(size):
            row=min(pool,key=lambda r:(counts[r["family"]],r["id"]))
            pool.remove(row);counts[row["family"]]+=1;rows.append(row)
    return {"rows":rows,"manifest":{"examples":len(rows),"languages":{"en":size,"fr":size},
            "corpus_sha256":digest(rows),"from_training_anchors_only":True,
            "exact_v5_evaluation_question_overlap":0,"changes_current_experiment":False,
            "new_tokenizer_preflight_required":True,"training_authorized":False}}

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--diagnostic",type=Path)
    p.add_argument("--bridge",action="store_true");a=p.parse_args()
    if not a.diagnostic and not a.bridge:p.error("Choose read-only operation")
    result={}
    if a.diagnostic:result["diagnostic"]=analyze_archive(a.diagnostic)
    if a.bridge:result["bridge"]=bridge()
    print(json.dumps(result,ensure_ascii=False,indent=2,allow_nan=False))

if __name__=="__main__":main()
