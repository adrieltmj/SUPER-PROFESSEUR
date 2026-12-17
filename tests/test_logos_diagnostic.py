from collections import Counter
import pytest
from super_professeur.logos_diagnostic import suite, diagnose, run_local

def test_suite():
    rows=suite()
    assert len(rows)==180
    assert set(Counter(r[0] for r in rows).values())=={36}
    assert len({r[0] for r in rows[:5]})==5
    assert rows==suite()

def test_oracle_scoring():
    answers=iter(str(row[4]) for row in suite(count=6))
    report=diagnose(lambda prompt:next(answers),count=6)
    assert report["passed"]==report["completed"]==30
    assert not report["frontier_capability_certified"]
    assert not report["training_authorized"]

def test_empty_response():
    report=diagnose(lambda prompt:"",count=1)
    assert report["passed"]==0 and report["completed"]==5
    assert all(r["error_kind"]=="empty" for r in report["rows"])

def test_inference_failure():
    def fail(prompt):
        raise RuntimeError("fixture")
    report=diagnose(fail,count=1)
    assert report["attempted"]==1 and report["completed"]==0
    assert report["rows"][0]["error_kind"]=="inference_error"

def test_deadline():
    t=[0]
    def clock():
        return t[0]
    def generate(prompt):
        t[0]+=1
        return "wrong"
    report=diagnose(generate,count=2,seconds=3,clock=clock)
    assert report["attempted"]==3 and report["planned"]==10

def test_inference_permission():
    with pytest.raises(PermissionError):
        run_local("missing")

@pytest.mark.parametrize("count",[0,37,True])
def test_invalid_count(count):
    with pytest.raises(ValueError):
        suite(count=count)
