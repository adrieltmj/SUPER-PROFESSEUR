"""GENESIS SUPREME II: committed, two-stage external polynomial evaluation.

The prediction stage receives development labels and reserved inputs only.
Operator-managed commitments do not prove external authorship or blindness.
"""
import argparse
from fractions import Fraction
from hashlib import sha256
import json
from pathlib import Path
import re
from .genesis_discovery import bounded_number,parse,fit_candidates,predict as evaluate,serialized
from .genesis_certificates import checksum,unique_object,reject_constant

VERSION="genesis-sealed-evaluation-v1"
HEX=re.compile(r"[0-9a-f]{64}")
IDENT=re.compile(r"[A-Za-z0-9_-]{1,80}")
MIN_CASES=8
MAX_CASES=20

def valid_hash(value):
    return isinstance(value,str) and bool(HEX.fullmatch(value))

def implementation_digest():
    root=Path(__file__).parent
    names=("genesis_external.py","genesis_discovery.py","genesis_certificates.py","math_tools.py")
    return checksum({n:sha256((root/n).read_bytes()).hexdigest() for n in names})

def validate_sheet(sheet):
    fields={"suite","declared_author","key_sha256","variables","degree","max_terms","tolerance","development","questions"}
    if not isinstance(sheet,dict) or set(sheet)!=fields:
        raise ValueError("Invalid evaluation sheet")
    if not isinstance(sheet["suite"],str) or not IDENT.fullmatch(sheet["suite"]):
        raise ValueError("Invalid suite identifier")
    author=sheet["declared_author"]
    if not isinstance(author,str) or not author.strip() or len(author)>200:
        raise ValueError("Declared author required")
    if not valid_hash(sheet["key_sha256"]):raise ValueError("Invalid answer key commitment")
    questions=sheet["questions"];dev=sheet["development"]
    if not isinstance(questions,list) or not MIN_CASES<=len(questions)<=MAX_CASES:
        raise ValueError("Expected eight to twenty reserved inputs")
    if not isinstance(dev,dict) or set(dev)!={"train","validation"}:
        raise ValueError("Development must contain training and validation only")
    ids=set()
    for row in questions:
        if not isinstance(row,dict) or set(row)!={"id","x"} or not isinstance(row["id"],str) or not IDENT.fullmatch(row["id"]) or row["id"] in ids:
            raise ValueError("Invalid or duplicate question; no reserved labels allowed")
        ids.add(row["id"])
    # Reuse existing bounded parser to check dimensions and disjoint input points.
    # The artificial zero values serve only schema validation and never enter fitting.
    n,degree,terms,tolerance,groups=parse({
        **{k:sheet[k] for k in ("variables","degree","max_terms","tolerance")},
        "observations":{**dev,"test":[{"x":q["x"],"y":"0"} for q in questions]}})
    return n,degree,terms,tolerance,groups

def predict(sheet):
    n,degree,terms,tolerance,groups=validate_sheet(sheet)
    ranked,metrics,attempted,singular=fit_candidates(groups["train"],groups["validation"],n,degree,terms)
    best=ranked[0];validation_error,train_error=metrics[best]
    constant=sum((y for _,y in groups["train"]),Fraction(0))/len(groups["train"])
    rows=[{"id":q["id"],"candidate":str(evaluate(best,x)),"baseline":str(constant)}
          for q,(x,_) in zip(sheet["questions"],groups["test"])]
    return {"protocol":VERSION,"sheet_sha256":checksum(sheet),"key_sha256":sheet["key_sha256"],
            "implementation_sha256":implementation_digest(),"model":serialized(best),
            "development_mse":{"train":str(train_error),"validation":str(validation_error)},
            "development_within_tolerance":train_error<=tolerance*tolerance and validation_error<=tolerance*tolerance,
            "equal_validation_alternatives":sum(metrics[m][0]==validation_error for m in ranked[1:]),
            "attempted_supports":attempted,"singular_supports":singular,"predictions":rows}

def score(sheet,key,predictions,*,predictions_sha256):
    if not valid_hash(predictions_sha256) or checksum(predictions)!=predictions_sha256:
        raise ValueError("Predictions differ from frozen commitment")
    _,_,_,tolerance,_=validate_sheet(sheet)
    if checksum(key)!=sheet["key_sha256"]:raise ValueError("Answer key differs from commitment")
    if not isinstance(key,dict) or set(key)!={"suite","answers"} or key["suite"]!=sheet["suite"]:
        raise ValueError("Invalid answer key")
    answers=key["answers"]
    if not isinstance(answers,list) or len(answers)!=len(sheet["questions"]):raise ValueError("Answer count mismatch")
    expected={}
    for row in answers:
        if not isinstance(row,dict) or set(row)!={"id","y"} or not isinstance(row["id"],str) or row["id"] in expected:
            raise ValueError("Invalid or duplicate answer")
        expected[row["id"]]=bounded_number(row["y"])
    if set(expected)!={q["id"] for q in sheet["questions"]}:raise ValueError("Answer IDs mismatch")
    # Recompute from the original label-free sheet, never from the key.
    # Require the complete frozen model/predictions and implementation to match.
    if predictions!=predict(sheet):raise ValueError("Frozen prediction or implementation mismatch")
    rows=[]
    candidate_sse=baseline_sse=Fraction(0)
    hits=baseline_hits=lost=0
    for row in predictions["predictions"]:
        observed=expected[row["id"]]
        candidate=Fraction(row["candidate"]);baseline=Fraction(row["baseline"])
        error=abs(candidate-observed);old_error=abs(baseline-observed)
        good=error<=tolerance;old_good=old_error<=tolerance
        hits+=good;baseline_hits+=old_good;lost+=old_good and not good
        candidate_sse+=error*error;baseline_sse+=old_error*old_error
        rows.append({**row,"observed":str(observed),"absolute_error":str(error),
                     "baseline_absolute_error":str(old_error),"within_tolerance":good,
                     "baseline_within_tolerance":old_good})
    n=len(rows);mse=candidate_sse/n;old_mse=baseline_sse/n
    checks={"development_within_tolerance":predictions["development_within_tolerance"],
            "no_equal_validation_alternatives":predictions["equal_validation_alternatives"]==0,
            "at_least_80_percent_within_tolerance":5*hits>=4*n,
            "test_rmse_within_tolerance":mse<=tolerance*tolerance,
            "strict_mse_gain_over_constant":mse<old_mse,
            "no_lost_baseline_success":lost==0}
    report={"protocol":VERSION,"suite":sheet["suite"],"declared_author":sheet["declared_author"],
            "sheet_sha256":checksum(sheet),"key_sha256":checksum(key),"predictions_sha256":predictions_sha256,
            "implementation_sha256":predictions["implementation_sha256"],"cases":n,
            "candidate":{"mse":str(mse),"within_tolerance":hits},
            "baseline":{"mse":str(old_mse),"within_tolerance":baseline_hits},
            "lost_baseline_successes":lost,"checks":checks,"proposed_task_gate_passed":all(checks.values()),
            "records":rows,"commitments_verified":True,"same_implementation_prediction_rechecked":True,
            "external_authorship_verified":False,"blindness_verified":False,"independent_validation":False,
            "scientific_discovery_verified":False,"neural_training_ready":False,"automatic_promotion":False,
            "limitations":["Operator must record key and prediction hashes with an independent custodian before revealing answers.",
                           "Input disjointness does not establish independent measurement provenance.",
                           "One bounded regression task does not qualify a general scientific assistant or its neural model."]}
    report["sha256"]=checksum(report)
    return report

def read(path):
    if path.stat().st_size>2*1024*1024:raise ValueError("JSON exceeds 2 MiB")
    return json.loads(path.read_text(encoding="utf-8"),object_pairs_hook=unique_object,parse_constant=reject_constant)

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    sub=parser.add_subparsers(dest="command",required=True)
    p=sub.add_parser("predict")
    p.add_argument("sheet",type=Path);p.add_argument("--output",type=Path,required=True)
    s=sub.add_parser("score")
    s.add_argument("sheet",type=Path);s.add_argument("key",type=Path);s.add_argument("predictions",type=Path)
    s.add_argument("--predictions-sha256",required=True);s.add_argument("--output",type=Path,required=True)
    args=parser.parse_args()
    try:
        if args.command=="predict":result=predict(read(args.sheet))
        else:result=score(read(args.sheet),read(args.key),read(args.predictions),predictions_sha256=args.predictions_sha256)
        with args.output.open("x",encoding="utf-8") as f:json.dump(result,f,ensure_ascii=False,indent=2,allow_nan=False)
    except (ValueError,TypeError,KeyError,RecursionError) as exc:parser.exit(1,str(exc)+"\n")
    print(json.dumps({"sha256":checksum(result),"proposed_task_gate_passed":result.get("proposed_task_gate_passed")},indent=2))
    return 0

if __name__=="__main__":raise SystemExit(main())
