import pytest
from super_professeur.logos_teacher_bridge import DOMAINS,bank,lesson,packet,receive
from super_professeur.logos_deep_learning import (diagnose,adaptive,consolidate,teach,
    plan_cycle,diagnostic_rows,verify_work,score,final_gate)
from super_professeur.logos_link import encode
from super_professeur.logos_reasoning_pilot import curriculum

def test_teacher_bank_and_transport():
    parts=[bank(s) for s in ("train","development","transfer")]
    assert list(map(len,parts))==[384,96,96]
    rows=sum(parts,[])
    assert len({r["id"] for r in rows})==576
    assert len({r["prompt"] for r in rows})==576
    assert all(score(r,r["chosen"])["correct"] for r in rows)
    assert all(verify_work(r,r["chosen"])["trace_certified"] for r in rows)
    good=parts[0][:12]
    assert receive(packet(good))["accepted"]==good
    altered={**good[0],"expected":"999"}
    result=receive(packet([altered,parts[1][0]]))
    assert not result["accepted"] and len(result["quarantine"])==2
    assert not receive(encode([{"k":"K","d":"history","l":"fr","s":"unverified teacher","t":"A factual claim"}]))["accepted"]

def test_diagnostic_adaptation_and_replay():
    dev=diagnostic_rows("development")
    transfer=diagnostic_rows("transfer")
    assert len(dev)==len(transfer)==24
    predictions={r["id"]:r["chosen"] for r in dev if r["topic"]!="mean"}
    chosen=adaptive(predictions,48)
    assert len(chosen)==48 and {r["topic"] for r in chosen}==set(DOMAINS)
    assert sum(r["topic"]=="mean" for r in chosen)>8
    assert len(consolidate(chosen))==144
    with pytest.raises(ValueError):
        diagnose({transfer[0]["id"]:"0"})
    with pytest.raises(ValueError):
        consolidate([dev[0]])
    assert "worked_solution" in teach("ohm_law",0,"fr")
    with pytest.raises(ValueError):
        teach("mean",1,"fr")

def test_plan_caps_and_trace():
    p=plan_cycle({})
    assert p["manifest"]["optimizer_steps_planned"]==36
    assert not p["manifest"]["training_performed"]
    with pytest.raises(ValueError):
        plan_cycle({},epochs=3)
    row=lesson("rectangle_area",0,"fr")
    assert score(row,row["expected"])["correct"]
    assert not verify_work(row,row["expected"])["trace_certified"]

def test_gate_regression_and_no_promotion():
    old=curriculum()
    def correct(rows): return {r["id"]:r["chosen"] for r in rows}
    def wrong(rows): return {r["id"]:"unknown" for r in rows}
    splits=("development","transfer")
    a={s:correct(old[s]) for s in splits}
    b={s:wrong(diagnostic_rows(s)) for s in splits}
    c={s:correct(diagnostic_rows(s)) for s in splits}
    assert final_gate(a,a,b,c,integrity=True)["eligible_for_manual_review"]
    assert not final_gate(a,a,b,b,integrity=True)["eligible_for_manual_review"]
    broken={s:dict(a[s]) for s in splits}
    broken["transfer"][old["transfer"][0]["id"]]="unknown"
    assert not final_gate(a,broken,b,c,integrity=True)["eligible_for_manual_review"]
    assert not final_gate(a,a,b,c,integrity=True)["automatic_promotion"]
