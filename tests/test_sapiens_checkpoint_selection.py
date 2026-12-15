import pytest
from super_professeur.sapiens_checkpoint_selection import partition,grade,Selection
from super_professeur.sapiens_curriculum_v3 import generate

def test_separation():
    p=partition()
    assert {k:len(v) for k,v in p.items()}=={"development":48,"final_validation":48,"transfer":48}
    sets=[{r["group"] for r in v} for v in p.values()]
    sets.append({r["group"] for r in generate()["train"] if "group" in r})
    assert all(not a&b for i,a in enumerate(sets) for b in sets[i+1:])

def test_grade_and_failure():
    rows=partition()["development"]
    r={"total":48,"records":[{"id":x["id"],"completed":True,"output":x["chosen"]} for x in rows]}
    g=grade(rows,r)
    assert g["correct"]==48 and g["complete_groups"]==16
    r["records"][0]["output"]="UNSUPPORTED"
    assert grade(rows,r)["complete_groups"]==15
    r["records"][0]["completed"]=False
    with pytest.raises(ValueError):grade(rows,r)

def metric(groups,correct):
    return {"complete_groups":groups,"correct":correct,"groups":16,"total":48}

def test_select_earliest_tie():
    s=Selection()
    assert s.observe(48,metric(5,20))==(True,False)
    assert s.observe(96,metric(5,20))==(False,True)
    assert s.best_step==48

def test_group_priority():
    s=Selection()
    s.observe(48,metric(5,25))
    assert s.observe(96,metric(6,23))==(True,False)
    assert s.best_step==96
    assert s.observe(144,metric(5,30))==(False,True)

def test_invalid_step():
    with pytest.raises(ValueError):Selection().observe(1,metric(1,3))
