"""Preparation III: sealed structured neural comparison, without model execution.

An independent custodian must hold the key and freeze prediction commitments.
This offline exact scorer cannot authenticate authorship, blindness or inference.
"""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import re
import unicodedata
from .genesis_certificates import checksum,unique_object,reject_constant
from .sapiens_scientific_curriculum import TOOLS

VERSION="sapiens-sealed-scientific-evaluation-v1"
DOMAINS=("reasoning","tool_selection","transfer","uncertainty","method_order")
ROLES=("base","candidate","deterministic")
IDENT=re.compile(r"[A-Za-z0-9_-]{1,80}")
HEX=re.compile(r"[a-f0-9]{64}")
MIN_PER_LANGUAGE=6
MAX_CASES=150
MAX_TEXT=8192
MAX_FILE=5*1024*1024

def hash_ok(v):
    return isinstance(v,str) and bool(HEX.fullmatch(v))

def ident(v):
    return isinstance(v,str) and bool(IDENT.fullmatch(v))

def normalized(s):
    return " ".join(unicodedata.normalize("NFKC",s).casefold().split())

def text(v,limit):
    return isinstance(v,str) and bool(v.strip()) and len(v)<=limit

def fingerprint():
    root=Path(__file__).parent
    return checksum({n:sha256((root/n).read_bytes()).hexdigest() for n in
        ("sapiens_sealed_evaluation.py","sapiens_scientific_curriculum.py","genesis_certificates.py")})

def validate_sheet(sheet):
    if not isinstance(sheet,dict) or set(sheet)!={"suite","declared_author","declared_custodian","key_sha256","questions"}:
        raise ValueError("Invalid evaluation sheet")
    if not ident(sheet["suite"]) or not hash_ok(sheet["key_sha256"]):
        raise ValueError("Invalid suite or key commitment")
    if not all(text(sheet[k],200) for k in ("declared_author","declared_custodian")) or normalized(sheet["declared_author"])==normalized(sheet["declared_custodian"]):
        raise ValueError("Distinct declared author and custodian required")
    rows=sheet["questions"]
    if not isinstance(rows,list) or not 60<=len(rows)<=MAX_CASES:raise ValueError("Expected 60-150 questions")
    ids={};prompts=set();coverage=Counter()
    for r in rows:
        if not isinstance(r,dict) or set(r)!={"id","domain","language","prompt"} or not ident(r["id"]) or r["id"] in ids:
            raise ValueError("Invalid or duplicate question")
        if r["domain"] not in DOMAINS or r["language"] not in ("fr","en") or not text(r["prompt"],MAX_TEXT):
            raise ValueError("Invalid question metadata")
        prompt=normalized(r["prompt"])
        if prompt in prompts:raise ValueError("Duplicate normalized prompt")
        prompts.add(prompt);ids[r["id"]]=r;coverage[(r["domain"],r["language"])]+=1
    if any(coverage[(d,l)]<MIN_PER_LANGUAGE for d in DOMAINS for l in ("fr","en")):
        raise ValueError("Each domain requires six French and six English cases")
    return ids

def valid_answer(answer,domain):
    if not isinstance(answer,dict):return False
    if domain=="method_order":
        if set(answer)!={"steps"}:return False
        steps=answer["steps"]
        return isinstance(steps,list) and 2<=len(steps)<=8 and all(ident(s) for s in steps) and len(set(steps))==len(steps)
    return (set(answer)=={"tool","arguments","result"}
            and isinstance(answer["tool"],str) and answer["tool"] in TOOLS
            and isinstance(answer["arguments"],dict) and isinstance(answer["result"],dict))

def key_index(sheet,key,questions):
    if checksum(key)!=sheet["key_sha256"]:raise ValueError("Answer key commitment mismatch")
    if not isinstance(key,dict) or set(key)!={"suite","nonce","answers"} or key["suite"]!=sheet["suite"] or not hash_ok(key["nonce"]):
        raise ValueError("Invalid key; custodian must use a private random 256-bit nonce")
    rows=key["answers"]
    if not isinstance(rows,list) or len(rows)!=len(questions):raise ValueError("Answer count mismatch")
    answers={}
    for r in rows:
        if not isinstance(r,dict) or set(r)!={"id","acceptable"} or not ident(r["id"]) or r["id"] not in questions or r["id"] in answers:
            raise ValueError("Invalid answer ID")
        choices=r["acceptable"]
        if not isinstance(choices,list) or not 1<=len(choices)<=3 or any(not valid_answer(v,questions[r["id"]]["domain"]) for v in choices):
            raise ValueError("Invalid structured target")
        hashes=[checksum(v) for v in choices]
        if len(set(hashes))!=len(hashes):raise ValueError("Duplicate target")
        answers[r["id"]]=choices
    if set(answers)!=set(questions):raise ValueError("Answer IDs mismatch")
    return answers

def freeze(sheet,outputs):
    questions=validate_sheet(sheet)
    if not isinstance(outputs,dict) or set(outputs)!=set(ROLES):
        raise ValueError("Base, candidate and deterministic outputs required")
    frozen={}
    for role in ROLES:
        model=outputs[role]
        if not isinstance(model,dict) or set(model)!={"configuration_sha256","runner_sha256","records"}:
            raise ValueError("Invalid output envelope")
        if not all(hash_ok(model[k]) for k in ("configuration_sha256","runner_sha256")):
            raise ValueError("Declared configuration and runner digests required")
        rows=model["records"]
        if not isinstance(rows,list) or len(rows)!=len(questions):raise ValueError("Prediction count mismatch")
        by_id={}
        for r in rows:
            if not isinstance(r,dict) or set(r)!={"id","status","output"} or not ident(r["id"]) or r["id"] not in questions or r["id"] in by_id:
                raise ValueError("Invalid or duplicate prediction ID")
            if r["status"] not in ("completed","unavailable") or not isinstance(r["output"],str) or len(r["output"])>MAX_TEXT:
                raise ValueError("Invalid prediction")
            if r["status"]=="unavailable" and r["output"]!="":raise ValueError("Unavailable prediction must be empty")
            by_id[r["id"]]=r
        if set(by_id)!=set(questions):raise ValueError("Prediction IDs mismatch")
        frozen[role]={**model,"records":[by_id[i] for i in sorted(questions)]}
    if frozen["base"]["configuration_sha256"]==frozen["candidate"]["configuration_sha256"]:
        raise ValueError("Base and adapted configurations must be distinct")
    if frozen["base"]["runner_sha256"]!=frozen["candidate"]["runner_sha256"]:
        raise ValueError("Base and adapted model must use the same declared runner")
    return {"protocol":VERSION,"sheet_sha256":checksum(sheet),"key_sha256":sheet["key_sha256"],
            "scorer_sha256":fingerprint(),"outputs":frozen}

def grade(raw,domain,choices):
    if raw["status"]!="completed":return {"available":False,"format_valid":False,"correct":False,"tool_correct":False}
    try:
        answer=json.loads(raw["output"],object_pairs_hook=unique_object,parse_constant=reject_constant)
        valid=valid_answer(answer,domain)
        exact=valid and checksum(answer) in {checksum(v) for v in choices}
        tool=valid and domain!="method_order" and any(answer["tool"]==v["tool"] for v in choices)
    except (ValueError,TypeError,RecursionError,OverflowError):
        valid=exact=tool=False
    return {"available":True,"format_valid":bool(valid),"correct":bool(exact),"tool_correct":bool(tool)}

def score(sheet,key,bundle,*,predictions_sha256):
    if not hash_ok(predictions_sha256) or checksum(bundle)!=predictions_sha256:
        raise ValueError("Predictions differ from frozen commitment")
    questions=validate_sheet(sheet)
    if not isinstance(bundle,dict) or set(bundle)!={"protocol","sheet_sha256","key_sha256","scorer_sha256","outputs"}:
        raise ValueError("Invalid prediction bundle")
    if bundle!=freeze(sheet,bundle["outputs"]):raise ValueError("Frozen bundle or scorer mismatch")
    answers=key_index(sheet,key,questions)
    output_index={role:{r["id"]:r for r in bundle["outputs"][role]["records"]} for role in ROLES}
    records=[]
    for i,q in sorted(questions.items()):
        records.append({"id":i,"domain":q["domain"],"language":q["language"],
                        "grades":{role:grade(output_index[role][i],q["domain"],answers[i]) for role in ROLES}})
    def summarize(rows):
        return {role:{k:sum(r["grades"][role][k] for r in rows) for k in
                      ("available","format_valid","correct","tool_correct")} for role in ROLES}
    def group(rows):
        return {"cases":len(rows),"metrics":summarize(rows)}
    totals=summarize(records)
    strata={d:group([r for r in records if r["domain"]==d]) for d in DOMAINS}
    languages={l:group([r for r in records if r["language"]==l]) for l in ("fr","en")}
    losses={role:sum(r["grades"][role]["correct"] and not r["grades"]["candidate"]["correct"] for r in records)
            for role in ("base","deterministic")}
    checks={"all_inference_completed":all(totals[r]["available"]==len(records) for r in ROLES),
            "candidate_all_outputs_valid":totals["candidate"]["format_valid"]==len(records),
            "strict_gain_over_base":totals["candidate"]["correct"]>totals["base"]["correct"],
            "at_least_deterministic_baseline":totals["candidate"]["correct"]>=totals["deterministic"]["correct"],
            "no_lost_base_successes":losses["base"]==0,
            "no_lost_deterministic_successes":losses["deterministic"]==0,
            "75_percent_each_domain":all(4*s["metrics"]["candidate"]["correct"]>=3*s["cases"] for s in strata.values()),
            "75_percent_each_language":all(4*s["metrics"]["candidate"]["correct"]>=3*s["cases"] for s in languages.values())}
    report={"protocol":VERSION,"suite":sheet["suite"],"declared_author":sheet["declared_author"],
            "declared_custodian":sheet["declared_custodian"],"sheet_sha256":checksum(sheet),
            "key_sha256":checksum(key),"predictions_sha256":predictions_sha256,
            "scorer_sha256":bundle["scorer_sha256"],"cases":len(records),"totals":totals,
            "domains":strata,"languages":languages,"lost_successes":losses,"checks":checks,
            "proposed_structured_task_gate_passed":all(checks.values()),"records":records,
            "commitments_verified":True,"external_authorship_verified":False,
            "blindness_verified":False,"inference_provenance_verified":False,
            "independent_validation":False,"pedagogical_quality_verified":False,
            "general_intelligence_qualified":False,"technical_pilot_ready":False,"automatic_promotion":False,
            "limitations":["Exact structured target matching, not execution or free-form scientific reasoning assessment.",
                           "Method-order tasks test ordering of declared step identifiers only, not teaching quality.",
                           "Declared author, custodian and inference hashes are not authenticated.",
                           "Custodian must retain sheet/key commitments before inference and prediction digest before revealing the key.",
                           "The nonce format is checked, but entropy and chronology are not proven. External provenance, actual inference and human review are separate requirements."]}
    report["sha256"]=checksum(report)
    return report

def read(path):
    if path.stat().st_size>MAX_FILE:raise ValueError("Input exceeds 5 MiB")
    return json.loads(path.read_text(encoding="utf-8"),object_pairs_hook=unique_object,parse_constant=reject_constant)

def main():
    p=argparse.ArgumentParser(description=__doc__);sub=p.add_subparsers(dest="command",required=True)
    f=sub.add_parser("freeze")
    for n in ("sheet","outputs"):f.add_argument(n,type=Path)
    f.add_argument("--output",type=Path,required=True)
    s=sub.add_parser("score")
    for n in ("sheet","key","bundle"):s.add_argument(n,type=Path)
    s.add_argument("--predictions-sha256",required=True);s.add_argument("--output",type=Path,required=True)
    args=p.parse_args()
    try:
        sheet=read(args.sheet)
        result=freeze(sheet,read(args.outputs)) if args.command=="freeze" else score(sheet,read(args.key),read(args.bundle),predictions_sha256=args.predictions_sha256)
        with args.output.open("x",encoding="utf-8") as out:json.dump(result,out,ensure_ascii=False,indent=2,allow_nan=False)
    except (ValueError,TypeError,KeyError,RecursionError) as exc:p.exit(1,str(exc)+"\n")
    print(json.dumps({"sha256":checksum(result),"proposed_structured_task_gate_passed":result.get("proposed_structured_task_gate_passed")},indent=2))
    return 0 if args.command=="freeze" or result["proposed_structured_task_gate_passed"] else 1

if __name__=="__main__":raise SystemExit(main())
