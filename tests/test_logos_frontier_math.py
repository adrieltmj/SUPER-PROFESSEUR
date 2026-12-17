import asyncio
from fractions import Fraction
from types import SimpleNamespace
import pytest
from super_professeur.logos_frontier_math import cases, grade, evaluate

def test_reproducibility_and_coverage():
    rows=list(cases(42,36))
    assert rows==list(cases(42,36))
    assert len({r[1] for r in rows})==6
    assert all(isinstance(r[3],Fraction) for r in rows)
    assert all(sum(r[1]==k for r in rows)==6 for k in {r[1] for r in rows})

@pytest.mark.parametrize("value,correct",[("2/4",True),("1/2",True),("0.5",False),("1/0",False),("answer 1/2",False),("9"*129,False)])
def test_exact_grader(value,correct):
    assert grade(value,Fraction(1,2)) is correct

@pytest.mark.parametrize("count",[0,257])
def test_bounds(count):
    with pytest.raises(ValueError):
        list(cases(42,count))

def test_report():
    class Model:
        async def generate(self,request):
            return SimpleNamespace(text="invalid")
    report=asyncio.run(evaluate(Model(),42,36))
    assert report["completed"]==36
    assert report["passed"]==0
    assert len(report["categories"])==6
    assert report["general_reasoning_certified"] is False
