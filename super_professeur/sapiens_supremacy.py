"""Expert programme readiness: measured evidence, separate corpus, conservative pilot planning."""
import argparse
from collections import Counter
import json
import math
from pathlib import Path
from .science import digest
from .sapiens_unified import build,grade_one,normalized
from .sapiens_expanded import generate,validate,grade
from .sapiens_qualification import skeleton,budget
from .sapiens_multitask_gpu import configuration,read_json
from .sapiens_preflight import estimate
from .sapiens_execution import plan

def combined():
    original,keys,manifest=build()
    extra=generate();extra_manifest=validate(extra)
    rows={};seen=set();ids=set();groups=Counter();train_templates=set();overlap=Counter()
    for split in ("train","validation","transfer"):
        rows[split]=[]
        for source,items in (("original",original[split]),("expanded",extra[split])):
            for r in items:
                key=normalized(r["prompt"])
                if key in seen or r["id"] in ids:raise ValueError("Duplicate prompt or ID in combined corpus")
                seen.add(key);ids.add(r["id"])
                valid=grade_one(r,keys[r["id"]],r["completion"]) if source=="original" else grade(r,r["completion"])
                if not valid:raise RuntimeError("Canonical answer rejected")
                row={k:r[k] for k in ("id","source","domain","family","language","prompt","completion")}
                rows[split].append(row)
                groups[(split,r["source"],r["language"])]+=1
                shape=(r["language"],skeleton(r["prompt"]))
                if split=="train":train_templates.add(shape)
                elif shape in train_templates:overlap[split]+=1
    data={"counts":{k:len(v) for k,v in rows.items()},
          "groups":[{"split":s,"source":c,"language":l,"examples":n} for (s,c,l),n in sorted(groups.items())],
          "canonical_targets_checked":len(ids),"canonical_targets_accepted":len(ids),
          "source_corpus_hashes":[manifest["corpus_sha256"],extra_manifest["corpus_sha256"]],
          "corpus_sha256":digest(rows),"numeric_mask_template_overlap":dict(overlap),
          "independent_semantic_review":False,"external_benchmark_completed":False,
          "combined_corpus_training_integrated":False}
    if data["counts"]!={"train":4416,"validation":984,"transfer":984}:raise RuntimeError("Unexpected combined corpus counts")
    return rows,data

def roadmap():
    # The only model exercised by the unified CPU smoke and tokenizer workflows.
    cfg=configuration("lora",1,4)
    _,corpus=combined()
    data={"pilot_configuration":cfg,"pilot_scope":"existing_3024_example_corpus",
          "pilot_resources":estimate(cfg),"expanded_corpus":corpus,
          "candidate_scale_ladder":[{"parameters":135000000,"status":"cpu_smoke_only"},
                                    {"parameters":1500000000,"status":"requires_model_revision_license_review"},
                                    {"parameters":7000000000,"status":"requires_prior_stage_quality_and_budget"},
                                    {"parameters":14000000000,"status":"requires_prior_stage_quality_and_budget"}],
          "gpu_smoke_verified":False,"full_neural_training_verified":False,
          "expert_quality_verified":False,"automatic_provisioning":False,
          "automatic_model_promotion":False}
    return data|{"report_sha256":digest(data)}

def preparation(audit,smoke,epochs,*,hourly_rate,maximum_cost,evaluation_seconds_per_case,setup_minutes="15"):
    cfg=configuration("lora",epochs,4)
    # Existing verified-plan builder rejects absent/mismatched GPU smoke or tokenizer evidence.
    proposal=plan(audit,smoke,cfg,hourly_rate=hourly_rate,maximum_cost=maximum_cost,
                  evaluation_seconds_per_case=evaluation_seconds_per_case,setup_minutes=setup_minutes)
    result={"configuration":cfg,"pilot_plan":proposal,
            "estimated_budget_passed":proposal["projection"]["within_declared_cap"],
            "requires_explicit_operator_authorization":True,"provider_budget_enforced":False,
            "training_started":False,"large_model_qualified":False}
    return result|{"report_sha256":digest(result)}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--output",type=Path)
    a=p.parse_args()
    result=roadmap()
    if a.output:
        with a.output.open("x",encoding="utf-8") as f:json.dump(result,f,indent=2,ensure_ascii=False,allow_nan=False)
    print(json.dumps(result,indent=2,ensure_ascii=False,allow_nan=False))
if __name__=="__main__":main()
