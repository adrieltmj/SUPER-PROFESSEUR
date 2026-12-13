"""Bounded LOGOS learning orchestration; all weight updates are explicit.

Only development diagnostics may drive the curriculum. Transfer results are
reserved for review. No network, GPU provisioning or background execution.
"""
import hashlib
import json
import re
from fractions import Fraction
from .logos_teacher_bridge import DOMAINS,LANGUAGES,bank,lesson,packet,receive,explanation
from .logos_intensive import normalize
from .logos_reasoning_pilot import curriculum as v3_curriculum
from .logos_link import encode
from .sapiens_training import encode as tokenize_lesson

MAX_NEW=96
MAX_REPLAY=96
MAX_TOKENS=65536

def value(text,domain):
    if type(text) is not str or len(text)>4096:
        return None
    try:
        answer=normalize(text)
    except (TypeError,ValueError,AttributeError):
        return None
    unit={"kinetic_energy":" J","rectangle_area":" m²","ohm_law":" V"}.get(domain,"")
    if unit:
        if not answer.endswith(unit):
            return None
        answer=answer[:-len(unit)].strip()
    if not re.fullmatch(r"[+-]?[0-9]{1,32}(?:/[0-9]{1,32}|\.[0-9]{1,32})?",answer):
        return None
    try:
        return Fraction(answer)
    except (ValueError,ZeroDivisionError):
        return None

def score(row,raw):
    v=value(raw,row["topic"])
    expected=value(row["expected"],row["topic"])
    if expected is None:
        raise ValueError("Invalid teacher answer")
    return {"id":row["id"],"correct":v is not None and v==expected,
            "format_valid":v is not None}

def diagnostic_rows(split):
    if split not in ("development","transfer"):
        raise ValueError("Evaluation split required")
    rows=bank(split)
    return [r for d in DOMAINS for l in LANGUAGES
            for r in [x for x in rows if x["topic"]==d and x["language"]==l][::4]]

def verify_work(row,raw):
    """DEEP REASONING: certify only canonical exact arithmetic traces.

    Equivalent alternative derivations may be valid but remain uncertified.
    """
    trusted=lesson(row["topic"],row["n"],row["language"])
    if row!=trusted:
        raise ValueError("Unrecognized source")
    checked=score(row,raw)
    if type(raw) is not str or len(raw)>4096:
        return {**checked,"trace_certified":False}
    def canonical(text):
        return " ".join(text.split())
    return {**checked,"trace_certified":checked["correct"] and canonical(raw)==canonical(trusted["chosen"])}

def diagnose(predictions):
    """NEURAL DIAGNOSTIC: no transfer data accepted."""
    rows=diagnostic_rows("development")
    allowed={r["id"] for r in rows}
    if type(predictions) is not dict or not set(predictions)<=allowed:
        raise ValueError("Only development case IDs allowed")
    if any(type(v) is not str or len(v)>4096 for v in predictions.values()):
        raise ValueError("Invalid prediction")
    cells={}
    for d in DOMAINS:
        for l in LANGUAGES:
            subset=[r for r in rows if r["topic"]==d and r["language"]==l]
            missing=sum(r["id"] not in predictions for r in subset)
            correct=sum(score(r,predictions[r["id"]])["correct"] for r in subset if r["id"] in predictions)
            wrong=len(subset)-correct-missing
            cells[d+":"+l]={"total":len(subset),"correct":correct,"wrong":wrong,"missing":missing,
                            "weight":1+wrong+missing}
    return cells

def adaptive(predictions,budget=48):
    """ADAPTIVE CURRICULUM: quota allocation and diverse training-only rows."""
    if type(budget) is not int or not len(DOMAINS)*len(LANGUAGES)<=budget<=MAX_NEW:
        raise ValueError("Invalid example budget")
    cells=diagnose(predictions)
    counts={k:1 for k in cells}
    for _ in range(budget-len(counts)):
        k=max(counts,key=lambda k:Fraction(cells[k]["weight"],counts[k]+1))
        counts[k]+=1
    rows=bank("train")
    chosen=[]
    for k,num in counts.items():
        d,l=k.split(":")
        pool=[r for r in rows if r["topic"]==d and r["language"]==l]
        chosen.extend(pool[i*len(pool)//num] for i in range(num))
    admitted=receive(packet(chosen))
    if admitted["quarantine"] or len(admitted["accepted"])!=budget:
        raise RuntimeError("Teacher admission failed")
    return admitted["accepted"]

def correction_lessons(predictions,budget=48):
    """ERROR LEARNING: teach verified related cases, never copy test answers."""
    rows=adaptive(predictions,budget)
    return {"diagnosis":diagnose(predictions),"lessons":rows,
            "packet_sha256":hashlib.sha256(packet(rows)).hexdigest(),
            "held_out_used_for_training":False}

def consolidate(new_rows,replay_count=96):
    """LONG-TERM CONSOLIDATION: exact V3 training replay, no test leakage."""
    if type(replay_count) is not int or not 0<=replay_count<=MAX_REPLAY:
        raise ValueError("Invalid replay count")
    if type(new_rows) is not list or not 1<=len(new_rows)<=MAX_NEW:
        raise ValueError("Invalid new lessons")
    if len({r["id"] for r in new_rows})!=len(new_rows):
        raise ValueError("Duplicate lesson")
    admitted=receive(packet(new_rows))
    if admitted["quarantine"] or admitted["accepted"]!=new_rows:
        raise ValueError("Only verified training lessons allowed")
    pool=v3_curriculum()["train"]
    # Interleave old language/topic cells instead of taking a single prefix.
    cells=[ [r for r in pool if r["topic"]==d and r["language"]==l]
             for d in ("linear_equation","mean") for l in LANGUAGES]
    interleaved=[r for group in zip(*cells) for r in group]
    replay=interleaved[:replay_count]
    return replay+new_rows

def teach(domain,n,lang):
    """TEACHING INTELLIGENCE: verified method, worked example and practice."""
    row=lesson(domain,n,lang)
    if row["split"]!="train":
        raise ValueError("Evaluation-only lesson")
    return explanation(row)

def plan_cycle(predictions,*,new_count=48,replay_count=96,epochs=1,token_budget=32768,tokenizer=None):
    """AUTONOMOUS LEARNING: bounded one-cycle plan, no execution or auto-repeat."""
    if type(epochs) is not int or not 1<=epochs<=2:
        raise ValueError("Invalid epochs")
    if type(token_budget) is not int or not 1<=token_budget<=MAX_TOKENS:
        raise ValueError("Invalid token cap")
    new=correction_lessons(predictions,new_count)
    rows=consolidate(new["lessons"],replay_count)
    manifest={"new_examples":len(new["lessons"]),"replay_examples":replay_count,
              "epochs":epochs,"optimizer_steps_planned":((len(rows)+3)//4)*epochs,
              "token_budget":token_budget,"input_tokens_all_epochs":None,
              "curriculum_sha256":hashlib.sha256(json.dumps(rows,sort_keys=True,ensure_ascii=False).encode()).hexdigest(),
              "automatic_promotion":False,"training_performed":False}
    if tokenizer is not None:
        encoded=[tokenize_lesson(tokenizer,r) for r in rows]
        used=sum(len(x) for x,y in encoded)*epochs
        if used>token_budget:
            raise ValueError("Token budget exceeded")
        manifest["input_tokens_all_epochs"]=used
    return {"rows":rows,"manifest":manifest,"diagnosis":new["diagnosis"]}

def final_gate(old_before,old_after,new_before,new_after,*,integrity):
    """FINAL VALIDATION: paired comparisons; never promote automatically."""
    old=v3_curriculum()
    def paired(rows,b,a):
        ids={r["id"] for r in rows}
        if type(b) is not dict or type(a) is not dict or set(b)!=ids or set(a)!=ids:
            raise ValueError("Incomplete paired evaluation")
        x=[score(r,b[r["id"]])["correct"] for r in rows]
        y=[score(r,a[r["id"]])["correct"] for r in rows]
        return {"total":len(rows),"before":sum(x),"after":sum(y),
                "gains":sum(not v and w for v,w in zip(x,y)),
                "regressions":sum(v and not w for v,w in zip(x,y))}
    old_results={s:paired(old[s],old_before[s],old_after[s]) for s in ("development","transfer")}
    new_results={s:paired(diagnostic_rows(s),new_before[s],new_after[s]) for s in ("development","transfer")}
    checks={"integrity":integrity is True,
            "old_retained":all(r["regressions"]==0 for r in old_results.values()),
            "new_gains":all(r["gains"]>0 and r["regressions"]==0 for r in new_results.values())}
    return {"old":old_results,"new":new_results,"checks":checks,
            "eligible_for_manual_review":all(checks.values()),
            "automatic_promotion":False,"external_quality_gate_passed":False}
