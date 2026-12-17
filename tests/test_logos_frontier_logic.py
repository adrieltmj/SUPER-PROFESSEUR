import asyncio
from types import SimpleNamespace
import pytest
from super_professeur.logos_frontier_logic import cases, evaluate

def test_reproducible_balanced_cases():
    rows=list(cases(19,32))
    assert rows==list(cases(19,32))
    assert [row[2] for row in rows].count("YES")==16
    assert [row[2] for row in rows].count("NO")==16
    assert len({row[0] for row in rows})==32

@pytest.mark.parametrize("count",[0,257])
def test_limits(count):
    with pytest.raises(ValueError):
        list(cases(19,count))

def test_constant_answer_cannot_pass():
    class Model:
        async def generate(self,request):
            return SimpleNamespace(text="YES")
    report=asyncio.run(evaluate(Model(),19,32))
    assert report["passed"]==16
    assert report["completed"]==32
    assert report["general_reasoning_certified"] is False
