import asyncio
import pytest
from fractions import Fraction
from super_professeur.sapiens_gsm8k import extract,load,evaluate
from super_professeur.contracts import ModelResponse
from super_professeur.providers import ProviderError

@pytest.mark.parametrize("text,expected",[("42",42),("work\nFinal answer: 42",42),("#### 1,200",1200),("Answer: 1/2",Fraction(1,2)),("Answer: 1/0",None),("Maybe 42 or 43",None),("Final answer: 42 dollars",None)])
def test_extract(text,expected):
    assert extract(text)==expected

def test_integrity():
    with pytest.raises(ValueError):load(b"not the external dataset")

def test_no_answer_leak():
    class Model:
        async def generate(self,req):
            assert "SECRET_REFERENCE" not in req.instruction
            return ModelResponse("Final answer: 42","fake")
    r=asyncio.run(evaluate(Model(),[{"question":"A word problem","answer":"SECRET_REFERENCE #### 42"}],1))
    assert r["passed"]==1 and r["inference_completed"]==1
    assert not r["training_contamination_ruled_out"]

def test_provider_failure():
    class Model:
        async def generate(self,req):raise ProviderError("offline")
    r=asyncio.run(evaluate(Model(),[{"question":"A word problem","answer":"#### 42"}],1))
    assert r["passed"]==0 and r["inference_completed"]==0


def test_malformed_grouping():
    assert extract("Final answer: 1,2") is None


def test_grouped_decimal():
    assert extract("Final answer: 1,200.50")==Fraction("1200.50")
