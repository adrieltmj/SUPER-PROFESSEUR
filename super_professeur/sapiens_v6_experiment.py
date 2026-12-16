"""V6 stage 08: matched CPU pilot preparation and checkpoint replay.
No training, downloads, workflow dispatch or authorization in this module.
"""
import math
from copy import deepcopy
from collections import Counter
from .sapiens_curriculum import digest
from .sapiens_training import MODEL,REVISION,SEED,MAX_LENGTH,encode
from .sapiens_independent import validate_hash
from .sapiens_v5_audit import evidence
from .sapiens_v6_architectures import SOURCE_ADAPTER,MAX_GENERATION_TOKENS
from .sapiens_v6_curriculum import Curriculum,sources,MICRO_BATCHES
from .sapiens_v6_objective import ARMS,plan,scalar_objective
from .sapiens_v6_repetition import generate as contrasts,audit as audit_contrasts
from .sapiens_v6_retention import RetentionGate,probes
from .sapiens_v4_cache import canonical

STEPS=24
TOTAL_SECONDS=1800
ARM_SECONDS=840
RESERVE_SECONDS=120
CLIP_NORM=1.0

def rate(step):
    if type(step) is not int or not 1<=step<=STEPS:raise ValueError("Unexpected pilot step")
    return 0.000025+0.000025*min(1.0,(step-1)/7)

@canonical
def schedule():
    """Freeze oracle-driven ordering, not measured mastery, for both arms."""
    c=Curriculum();lookup={r["id"]:r for r in sources()["corrective"]}
    batches=[];synthetic="a"*64
    for _ in range(STEPS//MICRO_BATCHES):
        block=c.next_block()
        if len(block)!=MICRO_BATCHES:raise ValueError("Incomplete matched schedule")
        rows=[]
        for batch in block:
            plan(batch,"supervised")
            rows.extend(sorted((lookup[x["id"]] for x in batch if x["source"]=="corrective"),key=lambda r:r["language"]))
        c.observe({"suite_sha256":digest(rows),"adapter_sha256":synthetic,
                   "records":[{"id":r["id"],"completed":True,"output":r["chosen"]} for r in rows]},synthetic)
        batches.extend(block)
    if len({(x["source"],x["id"]) for b in batches for x in b})!=4*STEPS:raise ValueError("Duplicate exposure")
    return batches

@canonical
def experiment():
    batches=schedule();corpus=sources();negative=contrasts();audit_contrasts(negative)
    lookup={(s,r["id"]):r for s,rows in corpus.items() for r in rows}
    pairs={r["method_id"]:r for r in negative}
    entries=[]
    for step,batch in enumerate(batches,1):
        indices=[]
        for i,x in enumerate(batch):
            row=lookup[x["source"],x["id"]]
            if x["source"]=="corrective" and row["id"] in pairs:
                p=pairs[row["id"]]
                if p["prompt"]!=row["prompt"] or p["chosen"]!=row["chosen"]:raise ValueError("Contrast lineage mismatch")
                indices.append({"index":i,"pair_id":p["id"]})
        entries.append({"step":step,"rate":rate(step),"batch":batch,"pairs":indices})
    if not any(x["pairs"] for x in entries):raise ValueError("No contrastive exposure")
    return {"model":MODEL,"revision":REVISION,"initial_adapter_sha256":SOURCE_ADAPTER,
            "seed":SEED,"device":"cpu","threads":2,"dtype":"float32","batch_size":4,
            "max_length":MAX_LENGTH,"max_generation_tokens":MAX_GENERATION_TOKENS,
            "optimizer":"AdamW","weight_decay":0.0,"gradient_clip_norm":CLIP_NORM,
            "arms":ARMS.copy(),"steps_per_arm":STEPS,"total_max_steps":2*STEPS,
            "arm_seconds":ARM_SECONDS,"total_seconds":TOTAL_SECONDS,"reserve_seconds":RESERVE_SECONDS,
            "checkpoint_interval":MICRO_BATCHES,"max_generation_checks_per_arm":76*(1+STEPS//MICRO_BATCHES),
            "schedule_policy":"matched_frozen_oracle_order_not_live_adaptive",
            "corpus_sha256":digest(corpus),"contrast_sha256":digest(negative),
            "development_sha256":digest(evidence()["development"]),"methods_sha256":digest(probes()),
            "entries":entries,"final_holdout_used":False,"execution_authorized":False}

def preflight(tokenizer):
    """Check every planned completion and every evaluation prefix; no truncation."""
    p=experiment()
    lookup={(s,r["id"]):r for s,rows in sources().items() for r in rows}
    pairs={r["id"]:r for r in contrasts()}
    positive_lengths=[];negative_lengths=[];eval_lengths=[]
    for entry in p["entries"]:
        for x in entry["batch"]:
            ids,labels=encode(tokenizer,lookup[x["source"],x["id"]])
            positive_lengths.append(len(ids))
            if len(ids)!=len(labels) or not any(t!=-100 for t in labels):raise ValueError("Invalid positive mask")
        for x in entry["pairs"]:
            pair=pairs[x["pair_id"]]
            ids,labels=encode(tokenizer,{**pair,"chosen":pair["rejected"]})
            negative_lengths.append(len(ids))
            if len(ids)!=len(labels) or not any(t!=-100 for t in labels):raise ValueError("Invalid negative mask")
    for row in evidence()["development"]+probes():
        prefix=tokenizer.apply_chat_template([{"role":"user","content":row["prompt"]}],tokenize=True,add_generation_prompt=True)
        if not prefix or len(prefix)+MAX_GENERATION_TOKENS>MAX_LENGTH:raise ValueError("Evaluation exceeds context budget")
        eval_lengths.append(len(prefix))
    return {"experiment_sha256":digest(p),"positives":len(positive_lengths),"negatives":len(negative_lengths),
            "max_positive_tokens":max(positive_lengths),"max_negative_tokens":max(negative_lengths),
            "max_evaluation_prefix_tokens":max(eval_lengths),"evaluation_checks":len(eval_lengths),
            "training_performed":False,"execution_authorized":False}

def finite_nonnegative(v):
    return type(v) in (int,float) and math.isfinite(v) and v>=0

def audit_step(arm,entry,record):
    """Recompute reported scalar objective; cannot certify actual gradients."""
    if not isinstance(record,dict) or record.get("step")!=entry["step"] or record.get("batch_sha256")!=digest(entry["batch"]) or record.get("rate")!=entry["rate"]:
        raise ValueError("Step identity mismatch")
    indices=[x["index"] for x in entry["pairs"]] if arm=="contrastive" else []
    penalties=record.get("penalties")
    if not isinstance(penalties,list) or any(not isinstance(x,list) or len(x)!=2 for x in penalties) or [x[0] for x in penalties]!=indices:
        raise ValueError("Wrong contrastive exposure")
    value=scalar_objective(entry["batch"],arm,record.get("positive_nll"),penalties)
    if not finite_nonnegative(record.get("loss")) or not math.isclose(value["total"],record["loss"],rel_tol=1e-5,abs_tol=1e-6):
        raise ValueError("Objective mismatch")
    before=record.get("gradient_norm_before");after=record.get("gradient_norm_after")
    if not finite_nonnegative(before) or not finite_nonnegative(after) or after>CLIP_NORM+1e-5 or not math.isclose(after,min(before,CLIP_NORM),rel_tol=1e-4,abs_tol=1e-5):
        raise ValueError("Invalid gradient clipping evidence")
    return value

def selected_plan(protocol):
    if protocol=="legacy":return experiment()
    if protocol=="reinforced":
        from .sapiens_v6_reinforced import reinforced_plan
        return reinforced_plan()
    raise ValueError("Unknown protocol")

def replay_trial(arm,trial,base_sha256,protocol="legacy"):
    """Validate completed evidence and reconstruct retention decisions."""
    p=selected_plan(protocol);validate_hash(base_sha256)
    if arm not in ARMS or not isinstance(trial,dict) or trial.get("arm")!=arm or trial.get("experiment_sha256")!=digest(p):
        raise ValueError("Wrong trial")
    if trial.get("initial_adapter_sha256")!=SOURCE_ADAPTER:raise ValueError("Wrong initial adapter")
    validate_hash(trial.get("environment_sha256"));validate_hash(trial.get("tokenizer_sha256"))
    elapsed=trial.get("elapsed_seconds")
    if not finite_nonnegative(elapsed) or elapsed<=0 or elapsed>ARM_SECONDS:raise ValueError("Arm budget exceeded")
    steps=trial.get("steps");checks=trial.get("checkpoints")
    if not isinstance(steps,list) or not 0<len(steps)<=STEPS or len(steps)%MICRO_BATCHES or not isinstance(checks,list) or len(checks)!=1+len(steps)//MICRO_BATCHES:
        raise ValueError("Incomplete trial evidence")
    for entry,record in zip(p["entries"],steps):audit_step(arm,entry,record)
    gate=RetentionGate(SOURCE_ADAPTER,base_sha256)
    for i,c in enumerate(checks):
        if not isinstance(c,dict) or c.get("step")!=i*MICRO_BATCHES:raise ValueError("Invalid checkpoint")
        d=gate.observe(c["step"],c["adapter_sha256"],c["base_sha256"],c["development"],c["methods"])
        restored=c.get("restoration")
        if d["restore_required"]:
            if not isinstance(restored,dict):raise ValueError("Missing restoration evidence")
            gate.acknowledge_restore(restored.get("adapter_sha256"),restored.get("base_sha256"),restored.get("optimizer_reset"))
        elif restored is not None:raise ValueError("Unexpected restoration")
    stop=trial.get("stop_reason")
    if gate.manifest()["halted"]:
        if stop!="retention_patience":raise ValueError("Wrong retention stop")
        reason="patience_or_budget"
    elif len(steps)==STEPS:
        if stop!="pilot_budget":raise ValueError("Wrong pilot stop")
        reason="authorized_budget"
    else:
        if stop!="time_budget":raise ValueError("Unexplained early stop")
        reason="authorized_budget"
    gate.finish(trial.get("final_adapter_sha256"),trial.get("final_base_sha256"),reason)
    return {"arm":arm,"steps":len(steps),"elapsed_seconds":elapsed,"retention":gate.manifest(),
            "environment_sha256":trial["environment_sha256"],"tokenizer_sha256":trial["tokenizer_sha256"],
            "baseline_observations_sha256":digest([checks[0]["development"],checks[0]["methods"]]),
            "trial_sha256":digest(trial)}

def compare_trials(trials,base_sha256,total_elapsed_seconds,protocol="legacy"):
    if not isinstance(trials,dict) or set(trials)!=set(ARMS):raise ValueError("Both arms required")
    result={k:replay_trial(k,trials[k],base_sha256,protocol) for k in ARMS}
    if any(len({r[k] for r in result.values()})!=1 for k in ("environment_sha256","tokenizer_sha256","baseline_observations_sha256")):
        raise ValueError("Unmatched baseline or environment")
    if not finite_nonnegative(total_elapsed_seconds) or not sum(r["elapsed_seconds"] for r in result.values())<=total_elapsed_seconds<=TOTAL_SECONDS:
        raise ValueError("Total budget exceeded")
    matched=len({r["steps"] for r in result.values()})==1
    return {"experiment_sha256":digest(selected_plan(protocol)),"arms":result,"matched_exposure":matched,
            "total_elapsed_seconds":total_elapsed_seconds,"causal_superiority_verified":False,
            "automatic_promotion":False,"release_ready":False}
