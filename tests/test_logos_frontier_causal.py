import asyncio
from fractions import Fraction
from types import SimpleNamespace
import pytest
from super_professeur.logos_frontier_causal import cases, evaluate

def test_coverage_and_reproducibility():
    rows=list(cases(27,36))
    assert rows==list(cases(27,36))
    assert len({r[1] for r in rows})==6
    assert all(sum(r[1]==k for r in rows)==6 for k in {r[1] for r in rows})

def test_collider_and_identification():
    rows=list(cases(27,6))
    worlds=[(a,b) for a in (0,1) for b in (0,1) if a or b]
    def conditional(b):
        matches=[a for a,b0 in worlds if b0==b]
        return Fraction(sum(matches),len(matches))
    assert rows[4][3]==conditional(1)-conditional(0)
    assert rows[5][3]=="NO"

@pytest.mark.parametrize("count",[0,257])
def test_bounds(count):
    with pytest.raises(ValueError):
        list(cases(27,count))

def test_report():
    class Model:
        async def generate(self,request):
            return SimpleNamespace(text="invalid")
    report=asyncio.run(evaluate(Model(),27,36))
    assert report["passed"]==0
    assert report["completed"]==36
    assert len(report["categories"])==6
    assert not report["general_reasoning_certified"]
