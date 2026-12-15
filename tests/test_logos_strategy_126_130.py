import pytest
from super_professeur.logos_strategy import solve,interval
from super_professeur.logos_external_eval import commit,evaluate
from super_professeur.sapiens_staged_diagnostics import diagnose
from super_professeur.sapiens_staged_training import curriculum

def test_routes_and_correction():
    r=solve({"distance_m":"120","speed_m_s":"6"},{"value":"30","unit":"m"})
    assert r["answer"]=={"value":"20"} and r["critique"]["issues"]==["value_mismatch","unit_mismatch"]
    assert solve({"voltage_v":"12","current_a":"2","duration_s":"5"})["answer"]=={"value":"120"}
    assert solve({"amount_mol":"3","volume_l":"2"})["answer"]=={"value":"3/2"}
    assert solve({"a":"1","b":"1","c":"5","d":"1","e":"-1","f":"1"})["answer"]=={"x":"3","y":"2"}
    assert solve({"unknown":"2"})["status"]=="abstained"
    assert solve({"a":"1","b":"1","c":"2","d":"2","e":"2","f":"4"})["status"]=="abstained"
    with pytest.raises(ValueError):solve({"distance_m":"2","speed_m_s":"0"})

def test_uncertainty():
    r=interval({"distance_m":["10","12"],"speed_m_s":["2","3"]})
    assert (r["minimum"],r["maximum"])==("10/3","6")
    with pytest.raises(ValueError):interval({"distance_m":["10","12"],"speed_m_s":["0","3"]})

def test_external():
    cases=[{"id":"one","inputs":{"distance_m":"125","speed_m_s":"5"},"expected":{"value":"25"},"unit":"s"}]
    c=commit(cases);assert evaluate(cases,c)["counts"]=={"correct":1}
    with pytest.raises(ValueError):evaluate([cases[0]|{"unit":"m"}],c)

def test_neural_diagnostics():
    _,_,heldout,_=curriculum()
    wrong={s:{r["id"]:"" for r in rows} for s,rows in heldout.items()}
    correct={s:{r["id"]:r["completion"] for r in rows} for s,rows in heldout.items()}
    r=diagnose({"before":wrong,"after":wrong})
    assert r["after_correct"]==0 and not r["pilot_quality_gate_passed"]
    assert r["categories"]["after"]["transfer"]=={"empty":10}
    r=diagnose({"before":wrong,"after":correct})
    assert r["after_correct"]==20 and r["pilot_quality_gate_passed"] and not r["promotion_allowed"]
