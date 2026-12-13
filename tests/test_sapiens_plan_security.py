import json
import pytest
from super_professeur.sapiens_planner import parse_plan
from super_professeur.sapiens import ReasoningError
from super_professeur.sapiens_grading import grade_task

@pytest.mark.parametrize("tool,inputs",[
("arithmetic",{"operation":"add","a":"1","b":"2","extra":"x"}),
("arithmetic",{"operation":"exec","a":"1","b":"2"}),
("arithmetic",{"operation":"add","a":{"$ref":"missing.result"},"b":"2"}),
("linear",{"a":"1","b":"2","c":"NaN"}),
("statistics",{"values":[]}),
("logic",{"premises":[],"conclusion":["shell","P"]}),
("science",{"protocol":"unknown","inputs":{}}),
("retrieve",{"topic":"x","domain":123})])
def test_semantic_shape_reject(tool,inputs):
    with pytest.raises(ReasoningError):
        parse_plan(json.dumps({"steps":[{"id":"a","tool":tool,"inputs":inputs,"dependencies":[]}]}))

def test_duplicate_keys():
    with pytest.raises(ReasoningError):parse_plan('{"steps":[],"steps":[]}')

def test_declared_reference():
    p={"steps":[{"id":"a","tool":"arithmetic","inputs":{"operation":"add","a":"1","b":"2"},"dependencies":[]},
                {"id":"b","tool":"linear","inputs":{"a":"1","b":"0","c":{"$ref":"a.result"}},"dependencies":["a"]}]}
    assert len(parse_plan(json.dumps(p)))==2

def test_no_inappropriate_units():
    assert not grade_task("Answer only the integer: 11 + 12","23 meters","23")["normalized"]
    assert grade_task("Answer only the integer in meters: travel at 3 m/s for 4 seconds.","12 meters","12")["normalized"]
