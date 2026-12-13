import asyncio
import json
import pytest
from super_professeur.sapiens_verify import verified,pair
from super_professeur.sapiens_compact import parse_compact,compare_proposals
from super_professeur.sapiens import ReasoningError,Step,execute_plan
from super_professeur.contracts import ModelResponse
from super_professeur.providers import ProviderError
from super_professeur.sapiens_audit import report

@pytest.mark.parametrize("op,a,b,r",[("add","1/3","1/6","1/2"),("subtract","2","3","-1"),("multiply","-2.5","4","-10"),("divide","3","2","3/2")])
def test_correct_and_corrupt(op,a,b,r):
    inputs={"operation":op,"a":a,"b":b}
    assert verified("arithmetic",inputs,{"result":r})["status"]=="verified"
    assert verified("arithmetic",inputs,{"result":"999"})["status"]=="mismatch"

def test_negative_decimal():
    assert pair("-0.5")==(-1,2)

def test_linear():
    assert verified("linear",{"a":"2","b":"6","c":"14"},{"kind":"unique","solution":"4"})["status"]=="verified"
    assert verified("linear",{"a":"0","b":"1","c":"2"},{"kind":"infinite"})["status"]=="mismatch"

def test_system():
    data=dict(a="2",b="1",c="5",d="1",e="-1",f="1")
    assert verified("linear_system",data,{"kind":"unique","x":"2","y":"1"})["status"]=="verified"
    assert verified("linear_system",data,{"kind":"unique","x":"1","y":"2"})["status"]=="mismatch"

@pytest.mark.parametrize("protocol,inputs,results",[
("constant-acceleration-v1",{"velocity":"2","acceleration":"3","seconds":"4"},{"displacement_m":"32","final_velocity_m_s":"14"}),
("kinetic-energy-v1",{"mass":"2","velocity":"3"},{"energy_J":"9"}),
("ohm-law-v1",{"current":"2","resistance":"5"},{"voltage_V":"10","power_W":"20"}),
("pendulum-small-angle-squared-v1",{"length":"2","gravity":"10"},{"period_squared_over_4pi_squared_s2":"1/5"})])
def test_science(protocol,inputs,results):
    assert verified("science",{"protocol":protocol,"inputs":inputs},{"results":results})["status"]=="verified"
    broken={**results,next(iter(results)):"999"}
    assert verified("science",{"protocol":protocol,"inputs":inputs},{"results":broken})["status"]=="mismatch"

def test_unknown_not_verified():
    assert verified("retrieve",{},{"status":"curated_reference"})["status"]=="not_checked"

def test_trace_verification():
    r=execute_plan([Step("a","arithmetic",{"operation":"multiply","a":"3","b":"7"})],None)
    assert r["steps"][0]["verification"]["status"]=="verified"
    assert r["steps"][0]["resolved_inputs"]["a"]=="3"

def test_corrupt_executor_fails_closed(monkeypatch):
    import super_professeur.sapiens as s
    monkeypatch.setattr(s,"execute_tool",lambda *args:{"result":"999"})
    r=s.execute_plan([Step("a","arithmetic",{"operation":"add","a":"1","b":"2"}),Step("b","linear",{},("a",))],None)
    assert r["status"]=="partial" and r["steps"][0]["output"]["status"]=="failed"
    assert r["steps"][1]["output"]["status"]=="blocked"

def test_compact():
    assert parse_compact('{"op":"add","a":"2","b":"3"}').inputs["a"]=="2"
    assert parse_compact('{"unsupported":true}') is None
    assert parse_compact('```json\n{"op":"add","a":"2","b":"3"}\n```').tool=="arithmetic"

@pytest.mark.parametrize("text",['{"op":"shell","a":"1","b":"2"}','{"op":"add","a":"1","a":"2","b":"3"}','{"op":"add","a":1,"b":"2"}','{"op":"add","a":"NaN","b":"2"}','prefix {"op":"add","a":"1","b":"2"}'])
def test_compact_reject(text):
    with pytest.raises(ReasoningError):parse_compact(text)

class Fake:
    def __init__(self,value):self.value=value
    async def generate(self,request):
        if self.value is None:raise ProviderError("offline")
        return ModelResponse(self.value,"fake")

def test_comparison():
    a='{"op":"add","a":"2","b":"3"}';b='{"op":"multiply","a":"2","b":"3"}'
    for values,status in [([a,a],"agreement"),([a,b],"disagreement"),([None,a],"single_proposal"),([None,None],"no_valid_proposal")]:
        r=asyncio.run(compare_proposals([Fake(x) for x in values],"test"))
        assert r["status"]==status and not r["verified"] and not r["executed"]

def test_ledger():
    r=report()
    assert r["total"]==10 and r["open_count"]==4 and not r["complete"]

def test_independent_logic_checker():
    from super_professeur.sapiens import logic_entailment
    inputs={"premises":[["implies","P","Q"],"Q"],"conclusion":"P"}
    result=logic_entailment(**inputs)
    assert verified("logic",inputs,result)["status"]=="verified"
    assert verified("logic",inputs,{**result,"entailed":True})["status"]=="mismatch"
    assert verified("logic",inputs,{**result,"counterexample":{"P":True,"Q":True}})["status"]=="mismatch"
