"""Acceptance ledger, explicitly distinguishing completed software from open capability gates."""
GATES=(
 ("01","Language model integration","live_inference_confirmed","Two SmolLM2 models and Qwen 1.5B ran on CPU."),
 ("02","Reasoning","bounded_software_validated","Allowlisted DAG and deterministic regression."),
 ("03","Context","bounded_software_validated","Private topic and numeric follow-up; no general conversational memory."),
 ("04","Multidisciplinary reasoning","bounded_software_validated","Math, logic, fixed scientific models and retrieval."),
 ("05","Mathematics","bounded_software_validated","Exact rational operations, equations and descriptive statistics."),
 ("06","Logic","bounded_software_validated","Propositional entailment; not general theorem proving."),
 ("07","Decomposition","open","Live general semantic decomposition not validated."),
 ("08","Planning","open","Unassisted sequence plans 2/4 per model; scaffolded Qwen planning 3/3. General planning open."),
 ("09","Multi-model coordination","open","Both models loaded; three scaffolded tasks solved by primary, no real fallback used."),
 ("10","Evaluation","open","External-suite runner implemented; independently supplied data and pedagogical validation pending."),
)

def report():
    rows=[{"id":i,"criterion":n,"status":s,"evidence":e} for i,n,s,e in GATES]
    return {"program":"SAPIENS","criteria":rows,"total":len(rows),
            "bounded_or_live_baseline_count":sum(r["status"]!="open" for r in rows),
            "open_count":sum(r["status"]=="open" for r in rows),
            "complete":False,"general_intelligence_certified":False}
