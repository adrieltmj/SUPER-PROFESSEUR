"""V3 preflight and lineage checks; no model download or training."""
import math
from .sapiens_curriculum import digest
from .sapiens_curriculum_v3 import generate,validate
from .sapiens_difficulty import schedule
from .sapiens_checkpoint_selection import partition,grade,Selection
from .sapiens_method_learning import prepare_pairs
from .sapiens_multidisciplinary_training import mixed_corpus
from .sapiens_multidisciplinary import generate as direct_suite
from .sapiens_v3_evaluation import suites,commitment
from .sapiens_independent import validate_hash
from .sapiens_training import BATCH,encode

def audit():
    splits=generate()
    corpus=validate(splits)
    rows=splits["train"]
    negatives=prepare_pairs(rows)
    order,scheduling=schedule(rows)
    mixed,mixed_info=mixed_corpus()
    dev=partition()["development"]
    held=suites()
    direct,_=direct_suite()
    norm=lambda x:" ".join(x.casefold().split())
    training={norm(r["prompt"]) for r in rows+mixed}
    evaluation={norm(r["prompt"]) for r in dev+[x for s in held.values() for x in s]}|{norm(r["prompt"]) for r in direct}
    if training&evaluation:raise ValueError("Training/evaluation overlap")
    if len(negatives)!=576 or sorted(order)!=list(range(576)) or len(mixed)!=176:raise ValueError("Training exposure mismatch")
    if sum(len(r) for r in held.values())+len(direct)!=348:raise ValueError("Evaluation size mismatch")
    return {"corpus_sha256":corpus["corpus_sha256"],"order_sha256":scheduling["order_sha256"],
            "mixed_sha256":mixed_info["corpus_sha256"],"suite_sha256":commitment(),
            "development_sha256":digest(dev),"arithmetic_examples":576,"mixed_examples":176,
            "max_optimizer_steps":(len(rows)+len(mixed))//BATCH,
            "max_development_generations":144,"paired_evaluation_generations":1044,
            "exact_prompt_overlap":0,"software_preflight_passed":True,
            "runtime_verified":False,"training_performed":False,"release_ready":False}

def tokenizer_preflight(tokenizer):
    rows=generate()["train"]
    mixed,_=mixed_corpus()
    pairs=prepare_pairs(rows)
    longest=0
    for r in rows+pairs+mixed:
        ids,labels=encode(tokenizer,r)
        if len(ids)!=len(labels) or all(v==-100 for v in labels) or labels[-1]!=tokenizer.eos_token_id:
            raise ValueError("Invalid encoded completion")
        longest=max(longest,len(ids))
    return {"encoded_examples":len(rows)+len(pairs)+len(mixed),"max_encoded_tokens":longest}

def checked_stage(report,expected_start,expected_base,steps):
    for field in ("adapter_before_sha256","adapter_after_sha256","base_before_sha256","base_after_sha256"):
        validate_hash(report.get(field))
    if report["adapter_before_sha256"]!=expected_start or report["base_before_sha256"]!=expected_base or report["base_after_sha256"]!=expected_base:
        raise ValueError("Broken adapter or frozen base lineage")
    if report["adapter_after_sha256"]==expected_start or report.get("base_unchanged") is not True or report.get("weights_changed") is not True:
        raise ValueError("Invalid parameter change")
    n=report.get("optimizer_steps")
    losses=report.get("losses")
    if type(n) is not int or n not in steps or report.get("examples")!=n*BATCH or not isinstance(losses,list) or len(losses)!=n or any(type(x) not in (int,float) or not math.isfinite(x) or x<0 for x in losses):
        raise ValueError("Invalid optimization evidence")
    return report["adapter_after_sha256"]

def lineage(initial,arithmetic,mixed):
    base=initial["base_after_sha256"]
    validate_hash(base)
    baseline=initial["adapter_after_sha256"]
    validate_hash(baseline)
    if initial.get("examples")!=384 or initial.get("optimizer_steps")!=96 or initial.get("base_before_sha256")!=base or initial.get("base_unchanged") is not True or initial.get("weights_changed") is not True:
        raise ValueError("Unexpected V2 baseline metadata")
    # V3 arithmetic is a continuation of the exact recovered V2 checkpoint.
    middle=checked_stage(arithmetic,baseline,base,(96,144))
    final=checked_stage(mixed,middle,base,(44,))
    if len({baseline,middle,final})!=3:raise ValueError("Adapter states must differ")
    if arithmetic.get("method_weight")!=0.25 or len(arithmetic.get("ranking_losses",[]))!=arithmetic["optimizer_steps"] or any(type(x) not in (float,int) or not math.isfinite(x) or x<0 for x in arithmetic["ranking_losses"]):
        raise ValueError("Invalid contrastive objective evidence")
    _,sched=schedule(generate()["train"])
    if arithmetic.get("curriculum_schedule")!=sched:raise ValueError("Schedule mismatch")
    dev=partition()["development"]
    selection=arithmetic["checkpoint_selection"]
    if selection.get("development_sha256")!=digest(dev) or selection.get("executed_steps")!=arithmetic["optimizer_steps"]:
        raise ValueError("Development commitment mismatch")
    history=selection["history"]
    if [h["step"] for h in history]!=list(range(48,arithmetic["optimizer_steps"]+1,48)):
        raise ValueError("Checkpoint history mismatch")
    replay=Selection()
    for i,h in enumerate(history):
        validate_hash(h["adapter_sha256"])
        g=grade(dev,h["observations"])
        improved,halt=replay.observe(h["step"],g)
        if h["grade"]!=g or h["improved"] is not improved or (halt and i!=len(history)-1):
            raise ValueError("Checkpoint selection evidence mismatch")
    selected=next(h for h in history if h["step"]==replay.best_step)
    if selection["selected_step"]!=replay.best_step or middle!=selected["adapter_sha256"] or selection.get("early_stopped") is not (arithmetic["optimizer_steps"]<144):
        raise ValueError("Wrong selected checkpoint")
    _,info=mixed_corpus()
    if mixed.get("mixed_curriculum")!=info or mixed.get("method_weight")!=0 or mixed.get("ranking_losses")!=[]:
        raise ValueError("Mixed training evidence mismatch")
    return {"baseline_v2":baseline,"v3_arithmetic":middle,"v3_final":final}

if __name__=="__main__":
    import json
    print(json.dumps(audit(),indent=2))
