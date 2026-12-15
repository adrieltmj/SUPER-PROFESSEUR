"""Acceptance ledger, explicitly distinguishing completed software from open capability gates."""
GATES=(
 ("01","Language model integration","live_inference_confirmed","Two SmolLM2 models and Qwen 1.5B ran on CPU."),
 ("02","Reasoning","bounded_software_validated","Allowlisted DAG and deterministic regression."),
 ("03","Context","bounded_software_validated","Private topic and numeric follow-up; no general conversational memory."),
 ("04","Multidisciplinary reasoning","bounded_software_validated","Math, logic, fixed scientific models and retrieval."),
 ("05","Mathematics","bounded_software_validated","Exact rational operations, equations and descriptive statistics."),
 ("06","Logic","bounded_software_validated","Propositional entailment; not general theorem proving."),
 ("07","Decomposition","open","V0.12.1 GSM8K 0/12 correct, 2 candidates; 9 ungrounded proposals and 1 malformed. Specialist V0.13 indexed 0/12; V0.15 assisted selection 0/12, numeric coverage 1/12."),
 ("08","Planning","open","Unassisted sequence plans 2/4 per model; scaffolded Qwen planning 3/3. General planning open."),
 ("09","Multi-model coordination","live_controlled_recovery_confirmed","V0.10 actual Qwen fallback succeeded 2/2 injected failure scenarios; natural failure rates unmeasured."),
 ("10","Evaluation","open","GSM8K development sample: generalist and specialist direct each 1/12, indexed specialist 0/12. V0.15 selection 0/12. V0.16 optimized profile 6/12, 12 completed, 6 unparsed before token limit; preliminary development threshold passed. V0.17 disjoint direct diagnostic 13/24, 2 wrong, 9 unparsed; 18/24 threshold failed. V0.18 controller automatically blocked indexed inference. Retrospective experimental regrade 22/24; official score unchanged. V0.19 paired inference 10/12 to 11/12, one gain, zero losses; fresh public disjoint evaluation 20/24, 24 completed, direct threshold passed (run 49076977754); combined gate remains open. V0.22 CPU adapter pilot actually updated 460800 parameters with frozen base unchanged: validation 0/48 to 29/48, transfer 0/48 to 12/48; both missed 36/48 threshold (run 49077520265). V0.23-V0.26 foundation CI passed; independent assessment, real replay improvement and qualified activation unproven. External quality and independent pedagogical evaluation remain open."),
)

def report():
    rows=[{"id":i,"criterion":n,"status":s,"evidence":e} for i,n,s,e in GATES]
    return {"program":"SAPIENS","criteria":rows,"total":len(rows),
            "bounded_or_live_baseline_count":sum(r["status"]!="open" for r in rows),
            "open_count":sum(r["status"]=="open" for r in rows),
            "complete":False,"general_intelligence_certified":False}
