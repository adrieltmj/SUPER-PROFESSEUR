"""Bounded paired development diagnostic. No training or promotion."""
import argparse
import asyncio
import json
from pathlib import Path
from .sapiens_adaptive_training import corpus,restore,verify_historical
from .sapiens_training import MODEL,REVISION,evaluate
from .sapiens_structural_search import rank,neural_scorer,contrast_scores

def sample(rows):
    groups={}
    for row in rows:
        groups.setdefault((row["family"],row["language"]),row)
    return list(groups.values())

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--historical",type=Path,required=True)
    p.add_argument("--output",type=Path,required=True)
    p.add_argument("--allow-download",action="store_true")
    p.add_argument("--calibrated",action="store_true")
    args=p.parse_args()
    if not args.allow_download:p.error("Explicit model download permission required")
    from .sapiens_cpu import CPUModel
    _,sets=corpus()
    cpu=CPUModel(MODEL,REVISION,True)
    _,historical=restore(cpu,args.historical)
    verify_historical(historical,sets)
    results={}
    for name,full in sets.items():
        rows=sample(full)
        direct=asyncio.run(evaluate(cpu,rows))
        records=[]
        for row in rows:
            if args.calibrated:
                result=rank(row["question"],lambda q,options:contrast_scores(
                    q,options,lambda q,o,**kw:neural_scorer(cpu,q,o,**kw)),canonical=True,min_margin=0.05)
            else:
                result=rank(row["question"],lambda q,options:neural_scorer(cpu,q,options))
            correct=result.get("status")=="candidate" and result.get("answer")==row["expected"]
            records.append({"id":row["id"],"family":row["family"],"language":row["language"],
                            "correct":correct,**result})
        results[name]={"total":len(rows),"direct_correct":direct["correct"],
                       "direct_completed":direct["completed"],
                       "lost_direct_correct":sum(a["correct"] and not b["correct"] for a,b in zip(direct["records"],records)),
                       "gained_over_direct":sum(not a["correct"] and b["correct"] for a,b in zip(direct["records"],records)),
                       "direct_records":direct["records"],
                       "hybrid_correct":sum(r["correct"] for r in records),
                       "hybrid_candidates":sum(r["status"]=="candidate" for r in records),
                       "hybrid_records":records}
    report={"model":MODEL,"revision":REVISION,"scope":"one development case per family and language",
            "ranking_mode":"canonical_prior_calibrated" if args.calibrated else "original",
            "prior_weight":0.5 if args.calibrated else None,
            "training_performed":False,"external_quality_gate_passed":False,
            "automatic_promotion":False,"results":results}
    args.output.parent.mkdir(parents=True,exist_ok=True)
    args.output.write_text(json.dumps(report,indent=2,ensure_ascii=False),encoding="utf-8")
    print(json.dumps({k:{n:v for n,v in r.items() if not n.endswith("records")} for k,r in results.items()},indent=2))
    return 0

if __name__=="__main__":raise SystemExit(main())
