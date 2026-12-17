import asyncio
from types import SimpleNamespace
import pytest
from super_professeur.logos_frontier_abstract import cases, evaluate

def test_reproducibility_and_coverage():
    rows=list(cases(31,36))
    assert rows==list(cases(31,36))
    assert len({r[1] for r in rows})==6
    assert all(sum(r[1]==k for r in rows)==6 for k in {r[1] for r in rows})
    assert list(cases(32,36))!=rows

@pytest.mark.parametrize("count",[0,257])
def test_bounds(count):
    with pytest.raises(ValueError):
        list(cases(31,count))

def test_oracle_report():
    answers=iter(r[3] for r in cases(31,36))
    class Oracle:
        async def generate(self,request):
            return SimpleNamespace(text=next(answers))
    report=asyncio.run(evaluate(Oracle(),31,36))
    assert report["passed"]==report["completed"]==36
    assert len(report["categories"])==6
    assert not report["general_reasoning_certified"]

def test_invalid_response():
    class Model:
        async def generate(self,request):
            return SimpleNamespace(text="invalid")
    report=asyncio.run(evaluate(Model(),31,36))
    assert report["passed"]==0
    assert report["completed"]==36
