"""Two-stage operator evaluation for externally supplied knowledge retrieval cases.

Question sheet commits to the answer key digest. Prediction never receives the key.
This protocol does not prove that an operator or model never saw the questions.
"""
import argparse
import hashlib
import json
from pathlib import Path
import re
from .knowledge import SEEDS
from .knowledge_bridges import eligible_documents
from .knowledge_retrieval_benchmark import baseline
from .knowledge_retrieval_v2 import rank_documents
from .knowledge_semantic_pilot import Encoder, choose_hybrid, MODEL, REVISION

MAX_CASES=300
HEX=re.compile(r"[0-9a-f]{64}")
IDENT=re.compile(r"[a-zA-Z0-9_-]{1,80}")

def digest(value):
    return hashlib.sha256(json.dumps(value,ensure_ascii=False,sort_keys=True,separators=(",",":"),allow_nan=False).encode()).hexdigest()

def snapshot(docs):
    return sorted(eligible_documents(docs).values(),key=lambda d:d.id)

def corpus_digest(docs):
    return digest([{"id":d.id,"sha256":d.digest} for d in docs])

def implementation_digest():
    root=Path(__file__).parent
    names=("knowledge_external.py","knowledge.py","knowledge_bridges.py","knowledge_retrieval_candidate.py",
           "knowledge_retrieval_v2.py","knowledge_retrieval_benchmark.py","knowledge_semantic_pilot.py")
    return digest({n:hashlib.sha256((root/n).read_bytes()).hexdigest() for n in names})

def validate_sheet(sheet):
    if not isinstance(sheet,dict) or set(sheet)!={"suite","declared_author","answer_key_sha256","questions"}:
        raise ValueError("Invalid question sheet")
    for name in ("suite","declared_author"):
        if not isinstance(sheet[name],str) or not sheet[name].strip() or len(sheet[name])>200:
            raise ValueError("Suite and author labels required")
    if not isinstance(sheet["answer_key_sha256"],str) or not HEX.fullmatch(sheet["answer_key_sha256"]):
        raise ValueError("Expected committed answer-key digest")
    questions=sheet["questions"]
    if not isinstance(questions,list) or not 1<=len(questions)<=MAX_CASES:
        raise ValueError("Invalid case count")
    ids=set();queries=set()
    for q in questions:
        if not isinstance(q,dict) or set(q)!={"id","query"}:
            raise ValueError("Questions cannot contain answers or domain hints")
        if not isinstance(q["id"],str) or not IDENT.fullmatch(q["id"]) or q["id"] in ids:
            raise ValueError("Invalid or duplicate case ID")
        if not isinstance(q["query"],str) or not q["query"].strip() or len(q["query"])>300:
            raise ValueError("Invalid query")
        normalized=" ".join(q["query"].casefold().split())
        if normalized in queries:raise ValueError("Duplicate query")
        ids.add(q["id"]);queries.add(normalized)
    return questions

def predict(sheet,docs=SEEDS,encoder=None):
    questions=validate_sheet(sheet)
    docs=snapshot(docs)
    if not docs:raise ValueError("Empty eligible corpus")
    ids=[d.id for d in docs]
    if encoder is not None:
        passage=encoder.encode([d.title+"\n"+d.body for d in docs],"passage: ")
        query=encoder.encode([q["query"] for q in questions],"query: ")
        similarities=(query@passage.T).tolist()
        if len(similarities)!=len(questions) or any(len(row)!=len(docs) for row in similarities):
            raise ValueError("Invalid similarity matrix")
    rows=[]
    for index,q in enumerate(questions):
        lexical=[r["document"]["id"] for r in rank_documents(docs,q["query"],limit=10)]
        if encoder is None:
            old=baseline(docs,q["query"],limit=3)
            candidate=lexical[:3]
        else:
            old=lexical[:3]
            candidate=choose_hybrid(lexical,dict(zip(ids,similarities[index])))
        rows.append({"id":q["id"],"baseline":old,"candidate":candidate})
    return {"sheet_sha256":digest(sheet),"answer_key_sha256":sheet["answer_key_sha256"],
            "corpus_sha256":corpus_digest(docs),"implementation_sha256":implementation_digest(),
            "mode":"hybrid" if encoder is not None else "lexical",
            "encoder":MODEL+"@"+REVISION if encoder is not None else None,"predictions":rows}

def score(sheet,key,predictions,docs=SEEDS,*,predictions_sha256):
    if not isinstance(predictions_sha256,str) or not HEX.fullmatch(predictions_sha256) or digest(predictions)!=predictions_sha256:
        raise ValueError("Predictions differ from frozen commitment")
    questions=validate_sheet(sheet)
    docs=snapshot(docs)
    by_id={d.id:d for d in docs}
    if digest(key)!=sheet["answer_key_sha256"]:
        raise ValueError("Answer key differs from commitment")
    if not isinstance(key,dict) or set(key)!={"suite","answers"} or key["suite"]!=sheet["suite"]:
        raise ValueError("Invalid answer key")
    if not isinstance(key["answers"],list) or len(key["answers"])!=len(questions):
        raise ValueError("Answer count mismatch")
    expected={}
    for a in key["answers"]:
        if not isinstance(a,dict) or set(a)!={"id","acceptable"} or not isinstance(a["id"],str) or a["id"] in expected:
            raise ValueError("Invalid answer record")
        acceptable=a["acceptable"]
        if not isinstance(acceptable,list) or len(acceptable)>5 or any(not isinstance(x,str) or x not in by_id for x in acceptable) or len(set(acceptable))!=len(acceptable):
            raise ValueError("Invalid eligible answer IDs")
        expected[a["id"]]=acceptable
    if set(expected)!={q["id"] for q in questions}:raise ValueError("Answer IDs mismatch")
    fields={"sheet_sha256","answer_key_sha256","corpus_sha256","implementation_sha256","mode","encoder","predictions"}
    if not isinstance(predictions,dict) or set(predictions)!=fields:
        raise ValueError("Invalid prediction envelope")
    if (predictions["sheet_sha256"]!=digest(sheet) or predictions["answer_key_sha256"]!=digest(key)
        or predictions["corpus_sha256"]!=corpus_digest(docs)
        or predictions["implementation_sha256"]!=implementation_digest()):
        raise ValueError("Evaluation snapshot mismatch")
    mode=predictions["mode"]
    if mode not in ("lexical","hybrid") or predictions["encoder"]!=(MODEL+"@"+REVISION if mode=="hybrid" else None):
        raise ValueError("Invalid evaluation mode")
    rows=predictions["predictions"]
    if not isinstance(rows,list) or len(rows)!=len(questions):raise ValueError("Prediction count mismatch")
    records=[]
    for q,r in zip(questions,rows):
        if not isinstance(r,dict) or set(r)!={"id","baseline","candidate"} or r["id"]!=q["id"]:
            raise ValueError("Prediction order mismatch")
        a=expected[q["id"]]
        out={"id":q["id"],"acceptable":a}
        for name in ("baseline","candidate"):
            ids=r[name]
            if not isinstance(ids,list) or len(ids)>3 or any(not isinstance(x,str) or x not in by_id for x in ids) or len(set(ids))!=len(ids):
                raise ValueError("Invalid predicted IDs")
            out[name]={"ids":ids,"top1":bool(a and ids and ids[0] in a),
                       "top3":bool(set(a)&set(ids)),"abstained":not ids}
        records.append(out)
    positive=[r for r in records if r["acceptable"]]
    negative=[r for r in records if not r["acceptable"]]
    domains={by_id[i].domain for r in positive for i in r["acceptable"]}
    scores={n:{"top1":sum(r[n]["top1"] for r in positive),"top3":sum(r[n]["top3"] for r in positive),
               "negative_abstentions":sum(r[n]["abstained"] for r in negative)} for n in ("baseline","candidate")}
    lost=[r["id"] for r in positive if r["baseline"]["top1"] and not r["candidate"]["top1"]]
    a,b=scores["baseline"],scores["candidate"]
    checks={"minimum_positive_cases":len(positive)>=54,"minimum_negative_cases":len(negative)>=27,
            "all_corpus_domains_represented":domains=={d.domain for d in docs},
            "no_lost_top1":not lost,"top1_gain":b["top1"]>a["top1"],"top3_no_decline":b["top3"]>=a["top3"],
            "abstention_no_decline":b["negative_abstentions"]>=a["negative_abstentions"],
            "minimum_top1_75_percent":bool(positive) and 4*b["top1"]>=3*len(positive),
            "minimum_abstention_75_percent":bool(negative) and 4*b["negative_abstentions"]>=3*len(negative)}
    return {"suite":sheet["suite"],"declared_author":sheet["declared_author"],"mode":mode,
            "sheet_sha256":digest(sheet),"answer_key_sha256":digest(key),"predictions_sha256":digest(predictions),
            "corpus_sha256":corpus_digest(docs),"implementation_sha256":implementation_digest(),
            "positive_cases":len(positive),"negative_cases":len(negative),"covered_domains":sorted(domains),
            "scores":scores,"lost_baseline_top1":lost,"checks":checks,"protocol_gate":all(checks.values()),
            "records":records,"independent_provenance_verified":False,"blindness_verified":False,
            "scientific_truth_verified":False,"automatic_promotion":False}

def unique_object(pairs):
    result={}
    for key,value in pairs:
        if key in result:raise ValueError("Duplicate JSON key")
        result[key]=value
    return result

def reject_constant(value):
    raise ValueError("Nonfinite JSON constant")

def read_json(path):
    if path.stat().st_size>1_000_000:raise ValueError("Input exceeds 1 MB")
    return json.loads(path.read_text(encoding="utf-8"),object_pairs_hook=unique_object,parse_constant=reject_constant)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    sub=p.add_subparsers(dest="command",required=True)
    commit=sub.add_parser("commit-key");commit.add_argument("key",type=Path)
    pred=sub.add_parser("predict");pred.add_argument("sheet",type=Path);pred.add_argument("--output",type=Path,required=True)
    pred.add_argument("--semantic",action="store_true");pred.add_argument("--allow-download",action="store_true")
    evaluate=sub.add_parser("score");evaluate.add_argument("sheet",type=Path);evaluate.add_argument("key",type=Path)
    evaluate.add_argument("predictions",type=Path);evaluate.add_argument("--predictions-sha256",required=True)
    evaluate.add_argument("--output",type=Path,required=True)
    args=p.parse_args()
    if args.command=="commit-key":
        print(digest(read_json(args.key)));return 0
    sheet=read_json(args.sheet)
    if args.command=="predict":
        if args.allow_download and not args.semantic:p.error("Download permission is only for semantic mode")
        result=predict(sheet,encoder=Encoder(args.allow_download) if args.semantic else None)
    else:
        result=score(sheet,read_json(args.key),read_json(args.predictions),predictions_sha256=args.predictions_sha256)
    # Prevent accidental overwrite of a previously frozen prediction or report.
    with args.output.open("x",encoding="utf-8") as f:json.dump(result,f,ensure_ascii=False,indent=2)
    summary={k:v for k,v in result.items() if k not in ("records","predictions")}
    if args.command=="predict":summary["predictions_sha256"]=digest(result)
    print(json.dumps(summary,ensure_ascii=False,indent=2))
    return 0 if args.command=="predict" or result["protocol_gate"] else 1

if __name__=="__main__":raise SystemExit(main())
