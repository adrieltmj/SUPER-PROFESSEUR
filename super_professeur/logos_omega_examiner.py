"""G7 offline examiner kit for externally supplied, hash-committed exams.

No real private exam is generated here. Never import this module in training.
The examiner retains the answer key offline, and independently checks that
questions match their declared mathematical parameters and are genuinely unseen.
Declared evaluation mode and examiner identity are not authenticated by this code.
"""
import hashlib
import json
from pathlib import Path
import re
from .logos_omega_foundation import DOMAINS,LANGS,parse,wilson,digest
from .logos_omega_data import dataset,protected_keys,problem_key,recompute
from .logos_omega_reasoning import solve

MIN_CELL=100
MAX_CASES=6000
MAX_BYTES=16*1024*1024
MODES=("neural_only","tool_assisted","symbolic_reference")

def read_committed(path,sha):
    p=Path(path)
    if not isinstance(sha,str) or not re.fullmatch("[0-9a-f]{64}",sha):
        raise ValueError("Pinned SHA-256 required")
    if p.is_symlink() or not p.is_file() or not 1<=p.stat().st_size<=MAX_BYTES:
        raise ValueError("Invalid exam file")
    data=p.read_bytes()
    if len(data)>MAX_BYTES or hashlib.sha256(data).hexdigest()!=sha:
        raise ValueError("Exam commitment mismatch")
    return json.loads(data)

def validate_questions(rows):
    if type(rows) is not list or not MIN_CELL*len(DOMAINS)*len(LANGS)<=len(rows)<=MAX_CASES:
        raise ValueError("Exam size out of bounds")
    excluded=protected_keys()|{r["canonical_problem_id"] for r in dataset()}
    from .logos_omega_internal_diagnostic import diagnostic_rows
    excluded.update(problem_key(r["domain"],r["parameters"]) for r in diagnostic_rows(excluded))
    cells={d+":"+l:0 for d in DOMAINS for l in LANGS}
    ids=set();problems=set();prompts=set()
    for row in rows:
        if type(row) is not dict or set(row)!={"id","domain","language","prompt","parameters"}:
            raise ValueError("Invalid question schema")
        d=row["domain"];l=row["language"];p=row["parameters"]
        if d not in DOMAINS or l not in LANGS or type(p) is not list:
            raise ValueError("Invalid exam domain, language or parameters")
        if type(row["prompt"]) is not str or not 1<=len(row["prompt"])<=2048 or not row["prompt"].strip():
            raise ValueError("Invalid exam prompt")
        # The declared parameter contract is ax+b=c for equations.
        solve(d,p)
        key=problem_key(d,p)
        identity=digest({"domain":d,"language":l,"prompt":row["prompt"],"parameters":p})
        normalized=" ".join(row["prompt"].casefold().split())
        if row["id"]!=identity or identity in ids or normalized in prompts:
            raise ValueError("Invalid or duplicate question identity")
        if key in excluded or key in problems:
            raise ValueError("Duplicate or previously used mathematical problem")
        ids.add(identity);problems.add(key);prompts.add(normalized);cells[d+":"+l]+=1
    if min(cells.values())<MIN_CELL:
        raise ValueError("Insufficient questions in a domain/language cell")
    return {"cases":len(rows),"cells":cells,"canonical_problem_overlap":0,
            "question_sha256":digest(rows),"independence_verified":False,
            "requires_examiner_review":True}

def validate_inference_questions(rows):
    """Validate only transport integrity; private arithmetic validation stays offline."""
    if type(rows) is not list or not MIN_CELL*len(DOMAINS)*len(LANGS)<=len(rows)<=MAX_CASES:
        raise ValueError("Inference question count out of bounds")
    ids=set();prompts=set()
    for row in rows:
        if type(row) is not dict or set(row)!={"id","prompt"}:
            raise ValueError("Inference requires question-only records")
        ident=row["id"];prompt=row["prompt"]
        if not isinstance(ident,str) or not re.fullmatch("[0-9a-f]{64}",ident):
            raise ValueError("Invalid inference question identity")
        if type(prompt) is not str or not 1<=len(prompt)<=2048 or not prompt.strip():
            raise ValueError("Invalid inference prompt")
        normalized=" ".join(prompt.casefold().split())
        if ident in ids or normalized in prompts:
            raise ValueError("Duplicate inference question")
        ids.add(ident);prompts.add(normalized)
    return {"cases":len(rows),"question_sha256":digest(rows)}

def inference_questions(rows):
    """Project a validated private exam to the only authorized GPU input."""
    validate_questions(rows)
    result=[{"id":row["id"],"prompt":row["prompt"]} for row in rows]
    validate_inference_questions(result)
    return result

def export_inference_questions(private_path,private_sha256,output):
    rows=read_committed(private_path,private_sha256)
    projected=inference_questions(rows)
    data=json.dumps(projected,sort_keys=True,ensure_ascii=False,separators=(",",":")).encode("utf-8")
    if len(data)>MAX_BYTES:
        raise ValueError("Inference export exceeds byte limit")
    with Path(output).open("xb") as f:
        f.write(data)
    return {"cases":len(projected),"private_questions_sha256":private_sha256,
            "inference_questions_sha256":hashlib.sha256(data).hexdigest()}

def validate_answer_key(rows,key):
    ids={r["id"] for r in rows}
    if type(key) is not dict or set(key)!=ids:
        raise ValueError("Complete answer key required")
    if any(type(x) is not str or not 1<=len(x)<=4096 for x in key.values()):
        raise ValueError("Invalid answer record")
    for row in rows:
        d=row["domain"]
        target=parse(key[row["id"]],d)
        declared=solve(d,row["parameters"])["answer"]
        independent=recompute({"topic":d,"parameters":row["parameters"]})
        if target is None or target!=parse(declared,d) or target!=parse(independent,d):
            raise ValueError("Answer key does not match declared arithmetic")

def seal_exam(private_path,key_path,*,private_sha256,key_sha256,output_dir):
    """Offline handoff; never send private questions, key, or seal to the GPU."""
    rows=read_committed(private_path,private_sha256)
    manifest=validate_questions(rows)
    key=read_committed(key_path,key_sha256)
    validate_answer_key(rows,key)
    projected=[{"id":r["id"],"prompt":r["prompt"]} for r in rows]
    validate_inference_questions(projected)
    data=json.dumps(projected,sort_keys=True,ensure_ascii=False,separators=(",",":")).encode("utf-8")
    if len(data)>MAX_BYTES:
        raise ValueError("Inference export exceeds byte limit")
    root=Path(output_dir)
    root.mkdir(mode=0o700,exist_ok=False)
    seal={"protocol":"omega-g7-seal-v1","cases":len(rows),"cells":manifest["cells"],
          "private_questions_sha256":private_sha256,"answer_key_sha256":key_sha256,
          "inference_questions_sha256":hashlib.sha256(data).hexdigest(),
          "independence_verified":False,"external_gate_passed":False}
    with (root/"inference.json").open("xb") as f:f.write(data)
    with (root/"seal.json").open("x",encoding="utf-8") as f:json.dump(seal,f,indent=2)
    return seal

def grade(rows,key,predictions,*,mode):
    manifest=validate_questions(rows)
    if mode not in MODES:
        raise ValueError("Explicit mode required")
    ids={r["id"] for r in rows}
    if type(key) is not dict or set(key)!=ids or type(predictions) is not dict or set(predictions)!=ids:
        raise ValueError("Complete answer key and prediction coverage required")
    if any(type(x) is not str or len(x)>4096 for m in (key,predictions) for x in m.values()):
        raise ValueError("Invalid answer record")
    counts={k:{"total":n,"correct":0,"format_valid":0} for k,n in manifest["cells"].items()}
    validate_answer_key(rows,key)
    for row in rows:
        ident=row["id"];d=row["domain"];l=row["language"]
        target=parse(key[ident],d)
        v=parse(predictions[ident],d)
        c=counts[d+":"+l]
        c["correct"]+=int(v is not None and v==target)
        c["format_valid"]+=int(v is not None)
    for c in counts.values():
        c["accuracy"]=c["correct"]/c["total"]
        c["wilson_95"]=wilson(c["correct"],c["total"])
    target_pass=all(c["accuracy"]>=.90 and c["wilson_95"][0]>=.80 for c in counts.values())
    return {"manifest":manifest,"mode":mode,"mode_independently_verified":False,
            "cells":counts,"correct":sum(c["correct"] for c in counts.values()),
            "accuracy":sum(c["correct"] for c in counts.values())/len(rows),
            "numeric_threshold_passed":target_pass,"retention_measured":False,
            "external_gate_passed":False,"automatic_promotion":False,
            "candidate_predictions_sha256":digest(predictions)}

def grade_committed(questions_path,key_path,predictions_path,*,questions_sha256,key_sha256,predictions_sha256,mode):
    rows=read_committed(questions_path,questions_sha256)
    key=read_committed(key_path,key_sha256)
    predictions=read_committed(predictions_path,predictions_sha256)
    report=grade(rows,key,predictions,mode=mode)
    report["file_commitments"]={"questions":questions_sha256,"key":key_sha256,"predictions":predictions_sha256}
    return report

def grade_paired(rows,key,base,candidate,*,mode):
    """Keep fixed 90%/Wilson gates and add paired retention across all cells."""
    before=grade(rows,key,base,mode=mode)
    after=grade(rows,key,candidate,mode=mode)
    cells={k:{"before":v["correct"],"after":after["cells"][k]["correct"],
              "lost":0,"gained":0,"total":v["total"]} for k,v in before["cells"].items()}
    for r in rows:
        ident=r["id"];d=r["domain"];target=parse(key[ident],d)
        b=parse(base[ident],d)==target
        a=parse(candidate[ident],d)==target
        c=cells[d+":"+r["language"]]
        c["lost"]+=int(b and not a)
        c["gained"]+=int(a and not b)
    for c in cells.values():
        c["retention"]=(c["before"]-c["lost"])/c["before"] if c["before"] else None
    lost=sum(c["lost"] for c in cells.values())
    retained=(before["correct"]-lost)/before["correct"] if before["correct"] else None
    checks={"accuracy_and_wilson":after["numeric_threshold_passed"],
            "retention_at_least_95":retained is not None and retained>=.95,
            "no_cell_regression":all(c["after"]>=c["before"] for c in cells.values())}
    return {"before":before,"after":after,"paired_cells":cells,"lost":lost,
            "gained":sum(c["gained"] for c in cells.values()),"retention":retained,
            "checks":checks,"numeric_paired_gate_passed":all(checks.values()),
            "external_gate_passed":False,"automatic_promotion":False}

def grade_paired_committed(questions_path,key_path,base_path,candidate_path,*,questions_sha256,key_sha256,base_sha256,candidate_sha256,mode):
    rows=read_committed(questions_path,questions_sha256)
    key=read_committed(key_path,key_sha256)
    base=read_committed(base_path,base_sha256)
    candidate=read_committed(candidate_path,candidate_sha256)
    report=grade_paired(rows,key,base,candidate,mode=mode)
    report["file_commitments"]={"questions":questions_sha256,"key":key_sha256,
                                "base":base_sha256,"candidate":candidate_sha256}
    return report


def grade_sealed(questions_path,key_path,base_path,candidate_path,seal_path,report_path,*,seal_sha256,report_sha256):
    """Bind offline scoring to an independently retained pre-inference seal.
    Hashes verify consistency, not the authenticity of the GPU operator.
    """
    from .logos_v3_provider import MANIFEST_SHA,ADAPTER_SHA
    from .logos_omega_gpu_exam import BASE_SHA
    seal=read_committed(seal_path,seal_sha256)
    gpu=read_committed(report_path,report_sha256)
    if type(seal) is not dict or seal.get("protocol")!="omega-g7-seal-v1":
        raise ValueError("Invalid exam seal")
    rows=read_committed(questions_path,seal.get("private_questions_sha256"))
    key=read_committed(key_path,seal.get("answer_key_sha256"))
    manifest=validate_questions(rows)
    validate_answer_key(rows,key)
    projection=[{"id":r["id"],"prompt":r["prompt"]} for r in rows]
    projected_bytes=json.dumps(projection,sort_keys=True,ensure_ascii=False,separators=(",",":")).encode("utf-8")
    projected_sha=hashlib.sha256(projected_bytes).hexdigest()
    if (seal.get("inference_questions_sha256")!=projected_sha or
        seal.get("cases")!=len(rows) or seal.get("cells")!=manifest["cells"]):
        raise ValueError("Sealed projection mismatch")
    expected={"question_file_sha256":projected_sha,
              "inference_questions_digest":digest(projection),"cases":len(rows),
              "base_parameter_sha256":BASE_SHA,"adapter_manifest_sha256":MANIFEST_SHA,
              "adapter_parameter_sha256":ADAPTER_SHA,"mode":"neural_only"}
    if type(gpu) is not dict or any(gpu.get(k)!=v for k,v in expected.items()):
        raise ValueError("GPU report commitment or model identity mismatch")
    for field in ("training_performed","answer_key_loaded","external_validation","automatic_promotion"):
        if gpu.get(field) is not False:
            raise ValueError("Invalid GPU execution declaration")
    before=read_committed(base_path,gpu.get("base_predictions_sha256"))
    after=read_committed(candidate_path,gpu.get("candidate_predictions_sha256"))
    result=grade_paired(rows,key,before,after,mode="neural_only")
    result["sealed_evidence"]={"seal_sha256":seal_sha256,"gpu_report_sha256":report_sha256,
        "private_questions_sha256":seal["private_questions_sha256"],
        "answer_key_sha256":seal["answer_key_sha256"],"inference_questions_sha256":projected_sha,
        "base_predictions_sha256":gpu["base_predictions_sha256"],
        "candidate_predictions_sha256":gpu["candidate_predictions_sha256"],
        "commitments_consistent":True,"operator_authenticity_verified":False}
    return result


def main():
    import argparse
    import sys
    if len(sys.argv)>1 and sys.argv[1]=="grade-sealed":
        g=argparse.ArgumentParser(description="Grade a sealed G7 neural exam offline.")
        for name in ("questions","key","base","candidate","seal","report","output"):
            g.add_argument("--"+name,required=True,type=Path)
        g.add_argument("--seal-sha256",required=True)
        g.add_argument("--report-sha256",required=True)
        a=g.parse_args(sys.argv[2:])
        result=grade_sealed(a.questions,a.key,a.base,a.candidate,a.seal,a.report,
                            seal_sha256=a.seal_sha256,report_sha256=a.report_sha256)
        with a.output.open("x",encoding="utf-8") as f:json.dump(result,f,ensure_ascii=False,indent=2)
        print(json.dumps({"cases":result["after"]["manifest"]["cases"],
                          "checks":result["checks"],"external_gate_passed":False},indent=2))
        return
    if len(sys.argv)>1 and sys.argv[1]=="seal":
        s=argparse.ArgumentParser(description="Offline G7 exam sealing; keep key and seal private.")
        s.add_argument("--questions",required=True,type=Path)
        s.add_argument("--questions-sha256",required=True)
        s.add_argument("--key",required=True,type=Path)
        s.add_argument("--key-sha256",required=True)
        s.add_argument("--output-dir",required=True,type=Path)
        a=s.parse_args(sys.argv[2:])
        seal=seal_exam(a.questions,a.key,private_sha256=a.questions_sha256,
                       key_sha256=a.key_sha256,output_dir=a.output_dir)
        print(json.dumps({"cases":seal["cases"],"inference_questions_sha256":seal["inference_questions_sha256"],
                          "external_gate_passed":False},indent=2))
        return
    p=argparse.ArgumentParser(description="Offline paired grading; never send the answer key to GPU.")
    for name in ("questions","key","base","candidate"):
        p.add_argument("--"+name,type=Path,required=True)
        p.add_argument("--"+name+"-sha256",required=True)
    p.add_argument("--mode",choices=MODES,required=True)
    p.add_argument("--output",type=Path,required=True)
    args=p.parse_args()
    report=grade_paired_committed(args.questions,args.key,args.base,args.candidate,
        questions_sha256=args.questions_sha256,key_sha256=args.key_sha256,
        base_sha256=args.base_sha256,candidate_sha256=args.candidate_sha256,mode=args.mode)
    with args.output.open("x",encoding="utf-8") as f:
        json.dump(report,f,ensure_ascii=False,indent=2)
    print(json.dumps({"cases":report["after"]["manifest"]["cases"],
        "before":report["before"]["accuracy"],"after":report["after"]["accuracy"],
        "retention":report["retention"],"checks":report["checks"],
        "external_gate_passed":False},indent=2))

if __name__=="__main__":main()
