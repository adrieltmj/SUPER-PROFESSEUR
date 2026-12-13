"""Conservative reference-choice specialist, separate from conversational generation.

Scores each passage against the question independently. No letter prediction and
no causal or factual verification. Only caller-selected, curated references.
"""
import argparse
import json
import math
from pathlib import Path
from .knowledge import SEEDS
from .knowledge_bridges import eligible_documents
from .knowledge_semantic_pilot import Encoder,MODEL,REVISION
from .sapiens_neural_curriculum import build_data

# Fixed numerical tie tolerance, not a calibrated confidence threshold.
TIE=0.000001

def choose(scores,minimum_gap=TIE):
    if not isinstance(scores,dict) or not 2<=len(scores)<=20:
        raise ValueError("Select two to twenty candidate IDs")
    if not math.isfinite(minimum_gap) or not TIE<=minimum_gap<=2:
        raise ValueError("Invalid gap")
    if any(not isinstance(i,str) or not i or type(v) not in (int,float) or not math.isfinite(v) or not -1.00001<=v<=1.00001
           for i,v in scores.items()):
        raise ValueError("Invalid similarity")
    order=sorted(scores,key=lambda i:(-scores[i],i))
    gap=scores[order[0]]-scores[order[1]]
    return {"status":"ranked_reference" if gap>minimum_gap else "ambiguous_reference",
            "selected_id":order[0] if gap>minimum_gap else None,
            "similarity_gap":gap,"scores":{i:scores[i] for i in order},
            "scientific_truth_verified":False,"confidence_calibrated":False,
            "production_eligible":False}

class ReferenceSelector:
    def __init__(self,docs,encoder):
        self.docs=eligible_documents(docs)
        if not self.docs:raise ValueError("Empty curated corpus")
        self.ids=sorted(self.docs)
        self.index={ident:i for i,ident in enumerate(self.ids)}
        self.encoder=encoder
        self.passages=encoder.encode([self.docs[i].body for i in self.ids],"passage: ")

    def score_queries(self,queries):
        if not isinstance(queries,(list,tuple)) or not 1<=len(queries)<=300 or any(not isinstance(q,str) or not q.strip() or len(q)>300 for q in queries):
            raise ValueError("Invalid query batch")
        result=(self.encoder.encode(list(queries),"query: ")@self.passages.T).tolist()
        if len(result)!=len(queries) or any(len(r)!=len(self.ids) for r in result):
            raise ValueError("Invalid similarity dimensions")
        return result

    def select(self,query,candidate_ids):
        if not isinstance(candidate_ids,(list,tuple)) or not 2<=len(candidate_ids)<=20 or any(not isinstance(i,str) for i in candidate_ids) or len(set(candidate_ids))!=len(candidate_ids):
            raise ValueError("Distinct candidate IDs required")
        if any(i not in self.docs for i in candidate_ids):
            raise LookupError("Candidate is not current curated evidence")
        values=self.score_queries([query])[0]
        result=choose({i:values[self.index[i]] for i in candidate_ids})
        result["references"]=[self.docs[i].public() for i in sorted(candidate_ids)]
        return result

def diagnostic(encoder):
    rows,manifest=build_data()
    selector=ReferenceSelector(SEEDS,encoder)
    report={}
    for part in ("validation","test","additional_holdout"):
        pairs=rows[part][::2]
        # Use concept titles exactly as the historical dense comparator did.
        scores=selector.score_queries([selector.docs[r["concept"]].title for r in pairs])
        records=[]
        for row,values in zip(pairs,scores):
            ids=row["document_ids"]
            mapping={i:values[selector.index[i]] for i in ids}
            result=choose(mapping)
            reverse=choose(dict(reversed(list(mapping.items()))))
            if result!=reverse:raise RuntimeError("Order-invariance regression")
            records.append({"concept":row["concept"],"candidate_ids":ids,
                            "selected_id":result["selected_id"],"gap":result["similarity_gap"],
                            "correct":result["selected_id"]==row["concept"]})
        report[part]={"pairs":len(records),"correct":sum(r["correct"] for r in records),
                      "abstentions":sum(r["selected_id"] is None for r in records),"records":records}
    historical={"validation":26,"test":27,"additional_holdout":23}
    checks={k:report[k]["pairs"]==27 and report[k]["correct"]>=v for k,v in historical.items()}
    return {"model":MODEL,"revision":REVISION,"manifest":manifest,
            "results":report,"historical_dense_no_decline":checks,
            "diagnostic_passed":all(checks.values()),"training_performed":False,
            "independent_validation":False,"scientific_truth_verified":False,
            "production_eligible":False,"automatic_promotion":False,
            "scope":"previously exposed two-reference selection; not open-domain retrieval"}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--allow-download",action="store_true")
    p.add_argument("--output",type=Path,required=True)
    args=p.parse_args()
    if not args.allow_download:p.error("Explicit download required")
    result=diagnostic(Encoder(True))
    args.output.parent.mkdir(parents=True,exist_ok=True)
    with args.output.open("x",encoding="utf-8") as f:json.dump(result,f,ensure_ascii=False,indent=2,allow_nan=False)
    print(json.dumps({"results":{k:{x:y for x,y in v.items() if x!="records"} for k,v in result["results"].items()},
                      "diagnostic_passed":result["diagnostic_passed"],"training_performed":False},indent=2))
    return 0 if result["diagnostic_passed"] else 1

if __name__=="__main__":raise SystemExit(main())
