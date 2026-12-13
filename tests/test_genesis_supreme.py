from copy import deepcopy
import pytest
from super_professeur.genesis_supreme import run,reproduce
from super_professeur.genesis_certificates import CertificateError

def example(fn=lambda x:x*x+1):
    rows=[{"x":[str(x)],"y":str(fn(x))} for x in range(-5,5)]
    return {"experiment":{"variables":1,"degree":2,"max_terms":2,"tolerance":"0",
                          "observations":{"train":rows[:6],"validation":rows[6:8],"test":rows[8:]}},
            "domain":[["-1","1"]],"assumptions":[],"relation":"ge","threshold":"0",
            "optimization_sense":"minimize","optimization_tolerance":"0",
            "candidates":[{"id":"left","x":["-1/2"],"measurement_error":"0","cost":1},
                          {"id":"right","x":["1/2"],"measurement_error":"0","cost":1}],
            "budget":1,"max_measurements":1,"model_uncertainty":"0"}

def test_integrated_workflow():
    r=run(example())
    assert r["induction"]["mse"]=={"train":"0","validation":"0","test":"0"}
    assert r["property"]["status"]=="property_proved_on_declared_domain"
    assert r["property_verification"]["certificate_checked"]
    assert r["optimization"]["optimum_bounds"]=={"lower":"1","upper":"1"}
    assert r["optimization_verification"]["certificate_checked"]
    assert r["experiment_design"]["request"]["hypotheses"][0]["terms"]==r["induction"]["selected_model"]
    assert r["experiment_design"]["request"]["hypotheses"][1]["terms"]==r["induction"]["alternative"]["model"]
    assert len(r["steps"])==4
    assert not r["scientific_discovery_verified"] and not r["automatic_promotion"]
    assert reproduce(r)["matches"]

def test_failed_holdout_stops_pipeline():
    d=example();d["experiment"]["observations"]["test"][0]["y"]="999"
    r=run(d)
    assert r["status"]=="stopped_after_induction"
    assert r["property"] is None and r["optimization"] is None and r["experiment_design"] is None
    assert len(r["steps"])==1
    assert r["induction"]["selected_model"]==run(example())["induction"]["selected_model"]

def test_refuted_property_not_promoted():
    r=run(example(lambda x:x))
    assert r["property"]["status"]=="counterexample_verified"
    assert r["property_verification"]["result"]["mathematical_refutation"]
    assert r["status"]=="research_plan_with_open_questions"
    assert r["optimization"]["best_feasible_objective"]=="-1"

def test_uncertainty_can_make_plan_inconclusive():
    d=example();d["model_uncertainty"]="1000"
    r=run(d)
    assert r["experiment_design"]["status"]=="no_discriminating_plan"
    assert "no_discriminating_measurement" in r["blockers"]

@pytest.mark.parametrize("case",["known","outside","constraint","dimension","bad_relation","bad_budget","negative_error","bad_sense"])
def test_input_guards(case):
    d=example()
    if case=="known":d["candidates"][0]["x"]=["0"]
    elif case=="outside":d["candidates"][0]["x"]=["3/2"]
    elif case=="constraint":d["assumptions"]=[{"relation":"ge","terms":[{"powers":[1],"coefficient":"1"}]}]
    elif case=="dimension":d["domain"].append(["0","1"])
    elif case=="bad_relation":d["relation"]="gt"
    elif case=="bad_budget":d["budget"]=0
    elif case=="negative_error":d["candidates"][0]["measurement_error"]="-1"
    else:d["optimization_sense"]="unknown"
    with pytest.raises(ValueError):run(d)

def test_verifier_failure_aborts(monkeypatch):
    def reject(report):raise CertificateError("Rejected certificate")
    monkeypatch.setattr("super_professeur.genesis_supreme.verify",reject)
    with pytest.raises(CertificateError):run(example())

def test_tampering():
    r=run(example());r["status"]="promoted"
    with pytest.raises(ValueError,match="checksum"):reproduce(r)
