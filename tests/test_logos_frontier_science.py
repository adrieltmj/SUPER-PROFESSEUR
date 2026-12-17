import asyncio
from fractions import Fraction
from types import SimpleNamespace
import pytest
from super_professeur.logos_frontier_science import cases, evaluate

def test_reproducibility_and_coverage():
    rows=list(cases(17,36))
    assert rows==list(cases(17,36))
    assert len({r[1] for r in rows})==6
    assert sum(isinstance(r[3],Fraction) for r in rows)==24
    assert all(r[3] in "ABCD" for r in rows if isinstance(r[3],str))

@pytest.mark.parametrize("count",[0,257])
def test_bounds(count):
    with pytest.raises(ValueError):
        list(cases(17,count))

def test_exact_oracle_and_report():
    expected=iter(str(r[3]) for r in cases(17,36))
    class Oracle:
        async def generate(self,request):
            return SimpleNamespace(text=next(expected))
    report=asyncio.run(evaluate(Oracle(),17,36))
    assert report["passed"]==report["completed"]==36
    assert len(report["categories"])==6
    assert not report["scientific_discovery_certified"]

def test_invalid_answers():
    class Model:
        async def generate(self,request):
            return SimpleNamespace(text="invalid")
    report=asyncio.run(evaluate(Model(),17,36))
    assert report["passed"]==0
    assert report["completed"]==36
