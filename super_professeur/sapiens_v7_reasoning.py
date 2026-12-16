"""V7 stage 04: forensic reasoning diagnostics, never a training corpus."""
import argparse
import hashlib
import io
import json
import re
import zipfile
from collections import Counter,defaultdict
from pathlib import Path
from .sapiens_curriculum import digest
from .sapiens_independent import number
from .sapiens_indexed import inspect
from .sapiens import ReasoningError
from .sapiens_v4_selection import grade
from .sapiens_v5_audit import evidence
from .sapiens_v6_retention import probes,method_scores
from .sapiens_v6_methods import grade_method
from .sapiens_v6_diagnostic_review import components
from .sapiens_v7_audit import analyze_archive,ARCHIVE_SHA,ARMS

def checked_expression(expression,question):
    if not expression:return None
    try:
        result=inspect(expression,question)
        return result if result.get("status")=="candidate" else None
    except (ReasoningError,ValueError,TypeError,KeyError,ArithmeticError,RecursionError):
        return None

def expression_features(expression,reference,question):
    actual=checked_expression(expression,question)
    expected=checked_expression(reference,question)
    if expected is None:raise ValueError("Unverifiable reference expression")
    if actual is None:return {"executable":False,"quantity_set_matches":None,"operation_sequence_matches":None,"numeric_matches_reference":None}
    return {"executable":True,
            "quantity_set_matches":set(actual["used_quantities"])==set(expected["used_quantities"]),
            "operation_sequence_matches":re.findall(r"[+*/-]",expression)==re.findall(r"[+*/-]",reference),
            "numeric_matches_reference":number(actual["answer"])==number(expected["answer"])}

def diagnose_development(row,output,strict_correct):
    if row["kind"]=="indexed":
        features=expression_features(output.strip(),row["chosen"],row["question"])
        if strict_correct:category="strict_correct"
        elif not features["executable"]:category="invalid_expression"
        elif not features["quantity_set_matches"]:category="quantity_set_mismatch"
        elif not features["operation_sequence_matches"]:category="operation_sequence_mismatch"
        else:category="other_expression_error"
    elif row["kind"]=="rational":
        try:number(output);parseable=True
        except ValueError:parseable=False
        features={"numeric_parseable":parseable}
        category="strict_correct" if strict_correct else ("wrong_numeric_answer" if parseable else "invalid_numeric_answer")
    elif row["kind"]=="exact":
        features={"expected_abstention":row["expected"] in ("UNKNOWN","UNSUPPORTED")}
        category="strict_correct" if strict_correct else ("abstention_failure" if features["expected_abstention"] else "exact_answer_mismatch")
    else:raise ValueError("Unknown development kind")
    return {"category":category,"strict_correct":bool(strict_correct),"features":features}

def diagnose_method(row,output):
    strict=grade_method(row,output)
    c=components(row,output)
    expression=None
    if strict["format_correct"]:expression=output.strip().splitlines()[0][6:].strip()
    elif len(output.strip().splitlines())==1:expression=output.strip().removeprefix("EXPR: ").strip()
    features=expression_features(expression,row["expression"],row["question"])
    return {"category":c["category"],"strict_correct":strict["correct"],
            "features":{**features,**{k:v for k,v in strict.items() if k!="correct"},**{k:v for k,v in c.items() if type(v) is bool}}}

def describe_checkpoint(check):
    rows=evidence()["development"];methods=probes();adapter=check["adapter_sha256"]
    correct,summary=grade(rows,check["development"],adapter,digest(rows))
    _,ms=method_scores(methods,check["methods"],adapter)
    result={}
    for row,record in zip(rows,check["development"]["records"]):
        result[row["id"]]={"suite":"development","language":row["language"],"stratum":row["stratum"],
            "critical":row["critical"],**diagnose_development(row,record["output"],correct[row["id"]])}
    for row,record in zip(methods,check["methods"]["records"]):
        if row["id"] in result:raise ValueError("Probe collision")
        result[row["id"]]={"suite":"methods","language":row["language"],"stratum":row["stratum"],
            "critical":False,**diagnose_method(row,record["output"])}
    if len(result)!=76:raise ValueError("Incomplete evidence")
    if sum(r["strict_correct"] for r in result.values() if r["suite"]=="development")!=summary["correct"] or sum(r["strict_correct"] for r in result.values() if r["suite"]=="methods")!=ms["correct"]:
        raise ValueError("Diagnostic changed strict grading")
    return result

def summarize(rows):
    buckets=defaultdict(Counter);features=defaultdict(Counter)
    for r in rows.values():
        buckets[(r["suite"],r["stratum"],r["language"])][r["category"]]+=1
        for k,v in r["features"].items():
            if v is not None:features[r["suite"]][k+"_measured"]+=1
            if v is True:features[r["suite"]][k+"_true"]+=1
    return {"categories_by_stratum":[{"suite":k[0],"stratum":k[1],"language":k[2],"counts":dict(v)} for k,v in sorted(buckets.items())],
            "features":{k:dict(v) for k,v in features.items()},
            "strict_correct":dict(Counter(r["suite"] for r in rows.values() if r["strict_correct"])),
            "critical_failures":sum(r["critical"] and not r["strict_correct"] for r in rows.values())}

def transitions(before,after):
    if set(before)!=set(after):raise ValueError("Mismatched observations")
    counts=Counter()
    for k,r in before.items():
        s=after[k]
        counts[(r["suite"],r["category"],s["category"])]+=1
    return [{"suite":k[0],"from":k[1],"to":k[2],"count":v} for k,v in sorted(counts.items())]

def analyze(path,v3,diagnostic):
    prior=analyze_archive(path,v3,diagnostic)
    raw=path.read_bytes()
    if hashlib.sha256(raw).hexdigest()!=ARCHIVE_SHA:raise ValueError("Archive changed")
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        trials={a:json.loads(z.read("r2-candidate/"+a+"/trial.json")) for a in ARMS}
    results={}
    for arm,t in trials.items():
        baseline=describe_checkpoint(t["checkpoints"][0])
        checks=[]
        for c in t["checkpoints"]:
            rows=describe_checkpoint(c)
            checks.append({"step":c["step"],"summary":summarize(rows),"transitions_from_baseline":transitions(baseline,rows)})
        results[arm]=checks
    return {"source_audit_sha256":digest(prior),"arms":results,
            "diagnosed_observations":2*4*76,"unique_development_and_reformatted_probes":76,
            "method_probes_independent":False,"semantic_understanding_verified":False,
            "operation_sequence_is_diagnostic_only":True,"development_answers_exported":False,
            "development_examples_for_training":False,"final_holdout_scored":False,"training_performed":False,
            "automatic_promotion":False}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ("archive","v3","diagnostic"):p.add_argument("--"+k,type=Path,required=True)
    a=p.parse_args();print(json.dumps(analyze(a.archive,a.v3,a.diagnostic),indent=2,allow_nan=False))
if __name__=="__main__":main()
