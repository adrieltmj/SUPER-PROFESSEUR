import asyncio
from fractions import Fraction
import pytest
from super_professeur.sapiens_indexed import quantities,inspect,propose
from super_professeur.sapiens_specialist_live import extract_specialist,evaluate
from super_professeur.sapiens import ReasoningError
from super_professeur.contracts import ModelResponse

Q="3 boxes have 8 items each. Remove 2."
def test_provenance():
    rows=quantities(Q)
    assert [r["value"] for r in rows]==["3","8","2"]
    assert all(Q[slice(*r["span"])]==r["value"] for r in rows)
    r=inspect("(N1*N2)-N3",Q)
    assert r["answer"]=="22" and r["arithmetic_checked"] and not r["semantic_verified"]
    assert r["used_quantities"]==["N1","N2","N3"]

@pytest.mark.parametrize("expr",["N4+N1","N1*8","N1+100","N1+1001","N1 N2","N1**N2","N1=3","N1;N2","N1+N2\nN3","1+0"])
def test_reject(expr):
    with pytest.raises(ReasoningError):inspect(expr,Q)

def test_signed_and_decimal():
    assert inspect("N1+N2","Values -2.5 and 1,200.50")["answer"]=="1198"
    assert inspect("N1*N2/100","25% of 80")["answer"]=="20"
    assert quantities("bad 1,2")==[]

def test_wrong_semantics_not_certified():
    r=inspect("N1+N2-N3",Q)
    assert r["answer"]=="9" and not r["semantic_verified"]

def test_division_zero():
    assert inspect("N1/0",Q)["status"]=="calculation_unresolved"

class Fake:
    def __init__(self,text):self.text=text
    async def generate(self,request):
        assert "SECRET_REFERENCE" not in request.instruction
        return ModelResponse(self.text,"fake")

def test_propose():
    r=asyncio.run(propose(Fake("N1*N2-N3"),Q))
    assert r["answer"]=="22" and r["model_calls"]==1 and not r["verified"]
    assert not r["eligible_for_teaching_as_fact"]

def test_boxed():
    assert extract_specialist(r"Work. \boxed{42}")==42
    assert extract_specialist(r"\boxed{1} or \boxed{42}") is None
    assert extract_specialist(r"\boxed{42} extra") is None
    assert extract_specialist(r"\boxed{1/2}")==Fraction(1,2)

def test_evaluation_no_leak():
    class Model:
        async def generate(self,request):
            assert "SECRET_REFERENCE" not in request.instruction
            return ModelResponse("N1*N2-N3" if "quantity labels" in request.instruction else r"\boxed{22}","fake")
    r=asyncio.run(evaluate(Model(),[{"question":Q,"answer":"SECRET_REFERENCE #### 22"}],count=1))
    assert r["direct_passed"]==r["indexed_passed"]==1 and not r["quality_gate_passed"]
