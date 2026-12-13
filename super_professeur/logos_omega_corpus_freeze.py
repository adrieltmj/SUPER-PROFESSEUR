"""G2: freeze and verify the scoped OMEGA training corpus.

This manifest certifies repository-generated arithmetic, not independent
pedagogical review, intellectual-property clearance, or pretraining cleanliness.
"""
import argparse
import hashlib
import json
from pathlib import Path
from fractions import Fraction
from .logos_omega_data import dataset,protected_keys,problem_key,recompute
from .logos_omega_foundation import digest,DOMAINS,LANGS
from .logos_omega_reasoning import solve,verify
from .logos_omega_knowledge import graph,learning_path

VERSION="omega-corpus-v1"
PIN="21b570673d643910864b570db32a6d0db05810c56405a3f2f0ccab4191c127bf"
SOURCES={"omega-diverse-teacher-v1":"repository-authored deterministic arithmetic",
         "omega-exact-teacher-v1":"repository-authored deterministic arithmetic"}
MAX_BYTES=64*1024*1024

def freeze():
    rows=list(dataset())
    if digest(rows)!=PIN or len(rows)!=14400:
        raise ValueError("Frozen corpus changed; explicit version review required")
    holdout=protected_keys()
    groups={};cells={};ids=set()
    nodes=graph()
    for row in rows:
        key=problem_key(row["topic"],row["parameters"])
        if key!=row["canonical_problem_id"] or key in holdout or row["id"] in ids:
            raise ValueError("Duplicate or protected problem")
        ids.add(row["id"])
        if row["source"] not in SOURCES or row["split"]!="train" or row["training_eligible"] is not True:
            raise ValueError("Unapproved corpus source")
        if row["prerequisites"]!=learning_path(row["topic"],nodes)[:-1]:
            raise ValueError("Prerequisite mismatch")
        proof=solve(row["topic"],row["parameters"])
        if proof["answer"]!=row["expected"] or recompute(row)!=row["expected"] or not verify(row["topic"],row["parameters"],proof):
            raise ValueError("Arithmetic verification failure")
        if not row["chosen"].endswith(("Réponse : " if row["language"]=="fr" else "Answer: ")+row["expected"]):
            raise ValueError("Completion mismatch")
        group=groups.setdefault(key,{})
        if row["language"] in group:
            raise ValueError("Duplicate language")
        group[row["language"]]=row["expected"]
        cell=f'{row["topic"]}:{row["level"]}:{row["language"]}'
        cells[cell]=cells.get(cell,0)+1
    if len(groups)!=7200 or any(set(g)!=set(LANGS) or len(set(g.values()))!=1 for g in groups.values()):
        raise ValueError("Bilingual pair mismatch")
    if len(cells)!=36 or set(cells.values())!={400}:
        raise ValueError("Cell imbalance")
    manifest={"version":VERSION,"corpus_sha256":PIN,"records":len(rows),"unique_problems":len(groups),
              "cells":cells,"protected_overlap":0,"arithmetic_verified":len(rows),
              "knowledge_sha256":digest(nodes),"sources":SOURCES,
              "external_source_records":0,"independent_pedagogy_review":False,
              "license_clearance_independently_verified":False,"training_performed":False}
    return rows,manifest

def export(root):
    rows,manifest=freeze()
    root=Path(root)
    root.mkdir(parents=True,exist_ok=False)
    path=root/"corpus.jsonl"
    with path.open("xb") as f:
        for row in rows:
            f.write((json.dumps(row,sort_keys=True,ensure_ascii=False,separators=(",",":"))+"\n").encode())
    manifest["jsonl_sha256"]=hashlib.sha256(path.read_bytes()).hexdigest()
    (root/"manifest.json").write_text(json.dumps(manifest,indent=2,ensure_ascii=False),encoding="utf-8")
    return manifest

def check(root):
    root=Path(root);p=root/"corpus.jsonl";m=root/"manifest.json"
    if root.is_symlink() or p.is_symlink() or m.is_symlink() or p.stat().st_size>MAX_BYTES or m.stat().st_size>65536:
        raise ValueError("Invalid corpus files")
    raw=p.read_bytes()
    rows,manifest=freeze()
    manifest["jsonl_sha256"]=hashlib.sha256(raw).hexdigest()
    if json.loads(m.read_text(encoding="utf-8"))!=manifest or [json.loads(x) for x in raw.splitlines()]!=rows:
        raise ValueError("Corpus artifact mismatch")
    return manifest

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--output",type=Path,required=True)
    a=p.parse_args()
    print(json.dumps(export(a.output),indent=2))
