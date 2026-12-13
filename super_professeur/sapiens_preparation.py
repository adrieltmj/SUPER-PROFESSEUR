"""Preparation I: deterministic inventory of historical training candidates.

A source URL, public repository or checksum is not a training-rights grant.
All historical datasets remain diagnostic-only pending explicit review.
"""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import re
import unicodedata
from .genesis_certificates import checksum
from .knowledge import SEEDS
from .sapiens_curriculum import generate,validate
from .sapiens_knowledge_pilot import build_data as historical
from .sapiens_neural_curriculum import build_data as paired

VERSION="sapiens-neural-preparation-inventory-v1"
ROOT=Path(__file__).resolve().parent.parent
FILES=("sapiens_preparation.py","sapiens_curriculum.py","sapiens_knowledge_pilot.py",
       "sapiens_neural_curriculum.py","knowledge.py","sapiens_indexed.py")

def normalize(text):
    return " ".join(unicodedata.normalize("NFKC",text).casefold().split())

def shape(text):
    return re.sub(r"\d+(?:[.,]\d+)?","<number>",normalize(text))

def duplicate_groups(items):
    counts=Counter(normalize(text) for text in items)
    return sum(1 for v in counts.values() if v>1)

def overlap(a,b):
    return len(set(map(normalize,a))&set(map(normalize,b)))

def audit():
    arithmetic=generate();am=validate(arithmetic)
    old_train,old_eval,old_manifest=historical()
    pairs,pm=paired()
    documents={d.id:d for d in SEEDS}
    if len(documents)!=len(SEEDS):raise ValueError("Duplicate document identity")
    partitions={k:{d["id"] for d in group} for k,group in pm["documents"].items()}
    old_training_ids={d for row in old_train for d in row["document_ids"]}
    new_holdout=partitions["additional_holdout"]
    pair_train_ids={d for row in pairs["train"] for d in row["document_ids"]}
    reserved=partitions["validation"]|partitions["test"]|new_holdout
    arithmetic_train=[r["question"] for r in arithmetic["train"]]
    arithmetic_eval=[r["question"] for k in ("validation","transfer") for r in arithmetic[k]]
    old_prompts=[r["prompt"] for r in old_train]
    old_eval_prompts=[r["prompt"] for group in old_eval.values() for r in group]
    pair_prompts=[r["prompt"] for r in pairs["train"]]
    pair_eval_prompts=[r["prompt"] for k in pairs if k!="train" for r in pairs[k]]
    # Compare complete normalized body text rather than document IDs alone.
    body_train=[documents[i].body for i in sorted(pair_train_ids)]
    body_holdout=[documents[i].body for i in sorted(reserved)]
    checks={
        "arithmetic_generator_reproduces":am["counts"]=={"train":192,"validation":48,"transfer":48},
        "arithmetic_exact_prompt_isolation":overlap(arithmetic_train,arithmetic_eval)==0,
        "historical_knowledge_prompt_isolation":overlap(old_prompts,old_eval_prompts)==0,
        "paired_prompt_isolation":overlap(pair_prompts,pair_eval_prompts)==0,
        "paired_document_id_isolation":not pair_train_ids&reserved,
        "paired_exact_body_isolation":overlap(body_train,body_holdout)==0,
        "additional_holdout_historical_exposure_detected":new_holdout<=old_training_ids,
        "all_seed_documents_editorially_curated":all(d.status=="curated_reference" and d.reviewer for d in SEEDS)}
    report={"protocol":VERSION,"implementation_sha256":checksum({n:sha256((ROOT/"super_professeur"/n).read_bytes()).hexdigest() for n in FILES}),
        "datasets":{
            "arithmetic":{"counts":am["counts"],"corpus_sha256":am["corpus_sha256"],
                          "origin":"project_declared_synthetic_templates","rights_review":"pending_explicit_owner_authorization",
                          "exact_normalized_question_overlap":overlap(arithmetic_train,arithmetic_eval),
                          "numeric_masked_template_overlap":len(set(map(shape,arithmetic_train))&set(map(shape,arithmetic_eval)))},
            "editorial_knowledge":{"documents":len(SEEDS),"domains":len({d.domain for d in SEEDS}),
                                  "document_manifest_sha256":checksum([{"id":d.id,"sha256":d.digest} for d in sorted(SEEDS,key=lambda d:d.id)]),
                                  "duplicate_normalized_body_groups":duplicate_groups(d.body for d in SEEDS),
                                  "source_urls_present":sum(bool(d.source) for d in SEEDS),
                                  "explicit_training_rights_records":0,
                                  "rights_review":"pending_per_document_provenance_and_rights_review",
                                  "historical_training_rows":len(old_train),"historical_evaluation_rows":{k:len(v) for k,v in old_eval.items()},
                                  "paired_rows":pm["row_counts"],"paired_concepts":pm["concept_counts"],
                                  "paired_row_sha256":pm["row_sha256"],
                                  "additional_holdout_previously_in_historical_training_data":len(new_holdout&old_training_ids),
                                  "paired_train_reserved_normalized_body_overlap":overlap(body_train,body_holdout)}},
        "checks":checks,"inventory_checks_passed":all(checks.values()),
        "historical_diagnostics_only":True,"approved_training_rows":0,
        "license_and_provenance_audit_complete":False,"independent_evaluation_available":False,
        "technical_pilot_ready":False,"neural_training_performed":False,"automatic_promotion":False,
        "blockers":["No explicit rights record for the synthetic curriculum or individual editorial bodies.",
                    "Historical additional holdout was included in earlier training data; no historical partition is independently blinded.",
                    "Exact and number-masked matching cannot establish semantic deduplication or base-model pretraining contamination.",
                    "New externally authored evaluation and a different training objective are required."],
        "limitations":["Counts are generated from this checkout, not proof of actual historical weight exposure.",
                       "No external source contents fetched, no licensing decision made from URLs.",
                       "No training export, model download, network access or paid computation."]}
    report["sha256"]=checksum(report)
    return report

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--output",type=Path,required=True);args=p.parse_args()
    r=audit()
    with args.output.open("x",encoding="utf-8") as f:json.dump(r,f,ensure_ascii=False,indent=2,allow_nan=False)
    print(json.dumps(r,ensure_ascii=False,indent=2))
    return 0 if r["inventory_checks_passed"] else 1

if __name__=="__main__":raise SystemExit(main())
