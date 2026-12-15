import pytest
from super_professeur.sapiens_expanded import generate,validate,grade,export
from super_professeur.sapiens_blind_eval import commit,grade as blind_grade
from super_professeur.sapiens_continual_v2 import retention
from super_professeur.sapiens_large_model_plan import estimate
from super_professeur.sapiens_pedagogical_alignment import pairs

def test_expanded(tmp_path):
    rows=generate();m=validate(rows)
    assert m["counts"]=={"train":2400,"validation":480,"transfer":480}
    assert all(grade(r,r["completion"]) for v in rows.values() for r in v)
    assert len({r["prompt"] for v in rows.values() for r in v})==3360
    assert len(export(tmp_path/"corpus")["files_sha256"])==5

def test_blind():
    suite={"name":"operator-test","source":"declared human author","cases":[{"id":"x","domain":"math","prompt":"What is one plus one in this test?","answer":"2","unit":"1"}]}
    c=commit(suite)
    assert "answer" not in c["prompts"][0]
    assert blind_grade(suite,c,[{"id":"x","answer":"2","unit":"1"}])["correct"]==1
    suite["cases"][0]["answer"]="3"
    with pytest.raises(ValueError):blind_grade(suite,c,[{"id":"x","answer":"2","unit":"1"}])

def test_retention():
    before={"original":{"a":True,"b":False,"c":True,"d":True}}
    assert retention(before,before)["internal_gate_passed"]
    assert not retention(before,{"original":{"a":False,"b":True,"c":True,"d":True}})["internal_gate_passed"]

def test_large():
    p=estimate("owner/model","a"*40,7_000_000_000,"qlora",1024,4,8,20)
    assert p["ideal_base_weight_bytes"]==3_500_000_000
    assert not p["training_qualified"]
    with pytest.raises(ValueError):estimate("owner/model","main",7_000_000_000,"lora",1024,4,8,20)

def test_alignment():
    rows,m=pairs()
    assert m["pairs"]==12
    assert all(r["chosen"]!=r["rejected"] and not r["human_reviewed"] for r in rows)
