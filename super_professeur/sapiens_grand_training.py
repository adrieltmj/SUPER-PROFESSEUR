"""Explicit full synthetic corpus SFT candidate; no provisioning or automatic promotion."""
import argparse
import json
import math
from pathlib import Path
from .science import digest
from .sapiens_supremacy import combined
from .sapiens_pedagogical_alignment import pairs
from .sapiens_staged_training import run,experiment_config
from .math_tools import rational

def curriculum():
    rows,manifest=combined()
    prefs,pm=pairs()
    train=rows["train"]
    train_ids={r["id"] for r in train}
    if any(p["source_training_id"] not in train_ids for p in prefs):raise RuntimeError("Invalid hint provenance")
    stages=[("multidisciplinary",train),("pedagogy",[{"id":"hint:"+p["id"],"source":"hint","prompt":p["prompt"],"completion":p["chosen"]} for p in prefs])]
    heldout={k:rows[k] for k in ("validation","transfer")}
    ids=[r["id"] for _,items in stages for r in items]
    evaluation_ids=[r["id"] for items in heldout.values() for r in items]
    if len(set(ids+evaluation_ids))!=len(ids)+len(evaluation_ids):raise RuntimeError("Identity collision")
    data={"version":"grand-synthetic-v1","corpus_sha256":manifest["corpus_sha256"],"corpus_counts":manifest["counts"],
          "stage_counts":{n:len(v) for n,v in stages},"evaluation_counts":{n:len(v) for n,v in heldout.items()},
          "training_ids":ids,"evaluation_ids":evaluation_ids,"preference_sha256":pm["sha256"],
          "pedagogy_objective":"supervised_hint_imitation_not_preference_optimization","independent_benchmark":False}
    return rows,stages,heldout,data|{"plan_sha256":digest(data)}

def plan(hourly_rate,maximum_cost,seconds_per_update,seconds_per_generation,setup_minutes="15"):
    from fractions import Fraction as F
    rate,cap,step,gen,setup=map(rational,(hourly_rate,maximum_cost,seconds_per_update,seconds_per_generation,setup_minutes))
    if min(rate,cap,step,gen)<=0 or setup<0 or max(rate,cap,step,gen,setup)>100000:raise ValueError("Invalid budget assumptions")
    _,stages,heldout,p=curriculum();cfg=experiment_config("grand","cuda")
    updates=sum(math.ceil(len(v)/cfg["batch"]) for _,v in stages)
    generations=2*(sum(map(len,heldout.values()))+5)
    duration=updates*step+generations*gen+setup*60;buffered=duration*rate/3600*F(5,4)
    data={"configuration":cfg,"curriculum_sha256":p["plan_sha256"],"optimizer_updates":updates,
          "generation_cases":generations,"estimated_seconds":str(duration),"buffered_compute_usd":str(buffered),
          "maximum_cost_usd":str(cap),"within_declared_cap":buffered<=cap,"provider_budget_enforced":False,
          "storage_network_tax_included":False,"operator_supplied_timings":True,"training_started":False,
          "model_scope":"existing_135M_technical_candidate_not_expert"}
    return data|{"report_sha256":digest(data)}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("action",choices=("plan","train"))
    for name in ("hourly-rate","maximum-cost","seconds-per-update","seconds-per-generation"):p.add_argument("--"+name,required=True)
    p.add_argument("--setup-minutes",default="15")
    p.add_argument("--output",type=Path)
    p.add_argument("--max-minutes",type=int)
    p.add_argument("--allow-compute",action="store_true")
    p.add_argument("--allow-download",action="store_true")
    a=p.parse_args()
    result=plan(a.hourly_rate,a.maximum_cost,a.seconds_per_update,a.seconds_per_generation,a.setup_minutes)
    if a.action=="train":
        if not a.output or not a.allow_compute or not result["within_declared_cap"] or a.max_minutes is None or not 1<=a.max_minutes<=1440:p.error("Explicit authorization, bounded runtime, new output and estimated budget required")
        if rational(a.hourly_rate)*a.max_minutes/60>rational(a.maximum_cost):p.error("Runtime cap exceeds compute budget")
        result=run(a.output,"cuda",allow_compute=True,allow_download=a.allow_download,preset="grand",max_minutes=a.max_minutes)
        result={"optimizer_steps":result["optimizer_steps"],"quality":result["quality"],"full_corpus_training_performed":result["full_corpus_training_performed"]}
    print(json.dumps(result,indent=2,ensure_ascii=False,allow_nan=False))
if __name__=="__main__":main()
