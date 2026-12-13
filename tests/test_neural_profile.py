import asyncio
from fractions import Fraction
import pytest
from super_professeur.sapiens_neural_profile import final_number,classify,evaluate,SYSTEM
from super_professeur.sapiens_cpu import CPUModel
from super_professeur.providers import ProviderError

@pytest.mark.parametrize("text,expected",[
(r"Work. \boxed{42}",42),
(r"Work. \[\boxed{42}\]",42),
(r"Work. \(\boxed{42}\).",42),
(r"Work. $\boxed{42}$",42),
(r"\boxed{\frac{1}{2}}",Fraction(1,2)),
(r"\boxed{\dfrac{-1}{2}}",Fraction(-1,2)),
("Final answer: 42",42),
(r"\boxed{1} or \boxed{42}",None),
(r"\[\boxed{42}",None),
(r"\boxed{42}$",None),
(r"\boxed{42} extra",None),
(r"\boxed{\frac{1}{0}}",None),
("Maybe 42 or 43",None),
("Work. 42",None)])
def test_final_number(text,expected):
    assert final_number(text)==expected

@pytest.mark.parametrize("text,stop,status",[
("unfinished","token_limit","unparsed_at_token_limit"),
("invalid","eos","unparsed_before_token_limit"),
("","eos","empty_output"),
("Final answer: 41","eos","wrong_answer"),
("Final answer: 42","eos","correct")])
def test_classification(text,stop,status):
    assert classify({"text":text,"stop_reason":stop},42)[0]==status

def test_no_reference_in_prompt():
    class Model:
        async def generate_profile(self,question,system_prompt,max_new_tokens):
            assert "SECRET_REFERENCE" not in question+system_prompt
            assert system_prompt==SYSTEM and max_new_tokens==1024
            return {"text":r"\boxed{42}","stop_reason":"eos","generated_tokens":8}
    rows=[{"question":"Question","answer":"SECRET_REFERENCE #### 42"} for _ in range(12)]
    r=asyncio.run(evaluate(Model(),rows))
    assert r["correct"]==12 and r["development_threshold_passed"]
    assert not r["independent_quality_gate_passed"]
    assert all("generation" in x for x in r["records"])

def test_failed_inference():
    class Model:
        async def generate_profile(self,*args):raise ProviderError("offline")
    r=asyncio.run(evaluate(Model(),[{"question":"Question","answer":"#### 42"}],count=1))
    assert r["correct"]==0 and r["inference_completed"]==0
    assert not r["development_threshold_passed"]

def test_budget_guard_without_loading_model():
    model=object.__new__(CPUModel)
    with pytest.raises(ProviderError):model._generate_profile("Q","S",1025)
    with pytest.raises(ProviderError):model._generate_profile("","S",1024)
