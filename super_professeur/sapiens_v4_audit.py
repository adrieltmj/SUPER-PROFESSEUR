"""No-model V4 engineering preflight; does not launch training or inference."""
import json
from .sapiens_curriculum import digest
from .sapiens_v4_balanced import normalize
from .sapiens_v4_rehearsal import corpus,plan,validate
from .sapiens_v4_evidence import generate,commitments,historical_prompts
from .sapiens_v4_runner import ordered_rows
from .sapiens_v4_selection import Selection,STEPS

def audit():
    sources=corpus();batches=plan();schedule=validate(batches)
    rows=ordered_rows(sources,batches)
    splits=generate(sources);hashes=commitments(splits)
    held={normalize(r["prompt"]) for group in splits.values() for r in group}
    if held.intersection(normalize(r["prompt"]) for r in rows):raise ValueError("New holdout contamination")
    if len(rows)!=832 or STEPS[-1]!=len(batches):raise ValueError("Unexpected training budget")
    selector=Selection(splits["development"],hashes["development"],historical_prompts(sources)|{normalize(r["prompt"]) for r in splits["final"]})
    if selector.history or selector.best is not None:raise ValueError("Unobserved selection must be empty")
    return {"schedule":schedule,"ordered_rows_sha256":digest(rows),"suite_commitments":hashes,
            "development_examples":len(splits["development"]),"final_examples":len(splits["final"]),
            "max_optimizer_steps":len(batches),"max_development_generations":len(STEPS)*len(splits["development"]),
            "final_evaluation_generations":2*len(splits["final"])+348,
            "software_preflight_only":True,"training_performed":False,
            "runtime_verified":False,"independent_validation":False,"release_ready":False}

if __name__=="__main__":print(json.dumps(audit(),indent=2,allow_nan=False))
