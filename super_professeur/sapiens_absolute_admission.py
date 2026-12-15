"""Fail-closed preparation for the expanded synthetic curriculum.
Review declarations are not independently authenticated. No training or promotion."""
import argparse
from collections import Counter
import json
from pathlib import Path
from .science import digest
from .sapiens_absolute_corpus import generate,validate
from .sapiens_supremacy import combined
from .sapiens_unified import normalized
from .sapiens_qualification import skeleton
from .sapiens_multitask_gpu import configuration,audit,load_tokenizer,read_json

VERSION="absolute-admission-v1"
CORPORA=("baseline","absolute_methods")
SPLITS=("train","validation","transfer")
def corpus():
    old,om=combined()
    new=generate();nm=validate(new)
    rows={s:old[s]+new[s] for s in SPLITS}
    ids=set();prompts=set();train_shapes=set();counts=Counter();overlap=Counter();train_families=set()
    for split in SPLITS:
        for row in rows[split]:
            ident=row["id"];p=normalized(row["prompt"])
            if ident in ids or p in prompts:raise ValueError("Exact duplicate across corpus")
            ids.add(ident);prompts.add(p)
            shape=(row["language"],skeleton(p))
            family=(row["source"],row["family"])
            key=(split,row["source"],row["language"])
            counts[key]+=1
            if split=="train":
                train_shapes.add(shape);train_families.add(family)
            else:
                if shape in train_shapes:overlap[(split,row["source"],"numeric_template")]+=1
                if family in train_families:overlap[(split,row["source"],"family")]+=1
    result={"schema":VERSION,"corpus_sha256":digest(rows),
            "counts":{s:len(rows[s]) for s in SPLITS},
            "sources":{"baseline":{"sha256":om["corpus_sha256"],"origin":"project_generated_synthetic","counts":om["counts"]},
                       "absolute_methods":{"sha256":nm["corpus_sha256"],"origin":"project_generated_synthetic","counts":nm["counts"]}},
            "canonical_targets_checked":len(ids),"exact_prompt_duplicates":0,
            "translation_groups_checked":nm["translation_groups"],
            "distribution":[{"split":s,"source":c,"language":l,"count":n} for (s,c,l),n in sorted(counts.items())],
            "overlap":[{"split":s,"source":c,"kind":k,"count":n} for (s,c,k),n in sorted(overlap.items())],
            "overlap_scope":"surface_numeric_mask_and_family_not_semantic_equivalence",
            "semantic_contamination_excluded":False,"external_benchmark_completed":False}
    if result["counts"]!={"train":8512,"validation":1496,"transfer":1496}:raise RuntimeError("Unexpected corpus counts")
    return rows,result

def review_status(manifest, declarations=None):
    if declarations is None:declarations={}
    if not isinstance(declarations,dict) or not set(declarations)<=set(CORPORA):raise ValueError("Unknown review corpus")
    result={}
    for name in CORPORA:
        item=declarations.get(name)
        if item is None:
            result[name]={"status":"missing","rights_declared":False,"science_review_declared":False};continue
        fields={"corpus_sha256","rights_status","scientific_status","rights_reference","scientific_reference","reviewer"}
        if not isinstance(item,dict) or set(item)!=fields or item["corpus_sha256"]!=manifest["sources"][name]["sha256"]:raise ValueError("Review must be bound to exact corpus")
        if item["rights_status"] not in ("approved","rejected","pending") or item["scientific_status"] not in ("approved","rejected","pending"):raise ValueError("Unknown review status")
        for k in ("rights_reference","scientific_reference","reviewer"):
            if not isinstance(item[k],str) or not 1<=len(item[k].strip())<=300 or any(ord(c)<32 for c in item[k]):raise ValueError("Invalid review reference")
        rights=item["rights_status"]=="approved";science=item["scientific_status"]=="approved"
        result[name]={"status":"declared_approved" if rights and science else "blocked","rights_declared":rights,"science_review_declared":science,"declaration_sha256":digest(item)}
    return result

def token_audit(rows,manifest,tokenizer,config):
    # Existing encoder checks EOS, target masking, context and generation limit.
    # Audit all splits but do not expose or export any encoded evaluation targets.
    _,stats=audit(tokenizer,rows,config)
    for split in SPLITS:
        if sum(group["examples"] for group in stats["splits"][split].values())!=len(rows[split]):raise RuntimeError("Incomplete tokenizer audit")
    return {"corpus_sha256":manifest["corpus_sha256"],"configuration":config,"token_audit":stats,
            "all_examples_checked":sum(map(len,rows.values())),"training_performed":False}

def admission(declarations=None,*,tokenizer=False,allow_download=False):
    rows,manifest=corpus()
    reviews=review_status(manifest,declarations)
    cfg=configuration("lora",1,4)
    tokens=None
    if tokenizer:
        tok,_=load_tokenizer(cfg,allow_download)
        tokens=token_audit(rows,manifest,tok,cfg)
    checks={"canonical_corpus":True,"tokenizer_checked":tokens is not None,
            "rights_and_scientific_review_declared":all(v["status"]=="declared_approved" for v in reviews.values())}
    result={"schema":VERSION,"corpus":manifest,"reviews":reviews,"tokens":tokens,"checks":checks,
            "preliminary_checks_passed":all(checks.values()),
            "review_authenticity_independently_verified":False,
            "training_authorized":False,"automatic_promotion":False,
            "next_gate":"independent_operator_review_and_versioned_training_integration"}
    return result|{"report_sha256":digest(result)}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--reviews",type=Path);p.add_argument("--tokenizer",action="store_true")
    p.add_argument("--allow-download",action="store_true");p.add_argument("--output",type=Path)
    a=p.parse_args()
    if a.allow_download and not a.tokenizer:p.error("Download only for explicit tokenizer audit")
    result=admission(read_json(a.reviews,16384) if a.reviews else None,tokenizer=a.tokenizer,allow_download=a.allow_download)
    if a.output:
        with a.output.open("x",encoding="utf-8") as f:json.dump(result,f,indent=2,ensure_ascii=False)
    print(json.dumps(result,indent=2,ensure_ascii=False))
if __name__=="__main__":main()
