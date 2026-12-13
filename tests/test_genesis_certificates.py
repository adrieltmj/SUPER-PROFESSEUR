from copy import deepcopy
from fractions import Fraction
import json
import pytest
from super_professeur.genesis_certificates import verify,checksum,CertificateError,unique_object,reject_constant
from super_professeur.genesis_optimization import optimize
from super_professeur.genesis_falsification import find

def terms(*pairs):
    return [{"powers":[p],"coefficient":str(c)} for p,c in pairs]

def opt(obj=None,sense="minimize",constraints=None,tolerance="0",seeds=None):
    return optimize({"domain":[["0","1"]],"constraints":constraints or [],"objective":obj or terms((2,1)),
                     "sense":sense,"tolerance":tolerance,"feasible_points":seeds or []})

def falsify(obj,kind="ge",assumptions=None):
    return find({"domain":[["0","1"]],"assumptions":assumptions or [],"claim":{"relation":kind,"terms":obj}})

def resign(report):
    report["sha256"]=checksum({k:v for k,v in report.items() if k!="sha256"})
    return report

def test_exact_and_approximate_certificates():
    for r in [opt(),opt(terms((2,1),(1,-1))),opt(terms((2,-1),(1,1)),sense="maximize")]:
        v=verify(r)
        assert v["certificate_checked"] and v["separate_implementation"] and not v["producer_reexecuted"]
        assert v["result"]["optimum_bounds"]==r["optimum_bounds"]
        assert not v["external_independent_review"] and not v["authenticity_verified"]
    assert verify(opt(sense="maximize"))["result"]["exact_optimum"]

def test_infeasible_and_missing_witness():
    for constraint in [{"relation":"ge","terms":terms((0,-1))},{"relation":"eq","terms":terms((2,1),(0,"-1/2"))}]:
        r=opt(constraints=[constraint])
        assert verify(r)["result"]["status"]==r["status"]

def test_falsification_outcomes():
    for r in [falsify(terms((2,1),(0,-1))),falsify(terms((2,1))),
              falsify(terms((1,1),(2,-1))),
              falsify(terms((0,-1)),assumptions=[{"relation":"ge","terms":terms((0,-1))}]),
              falsify(terms((2,1)),assumptions=[{"relation":"eq","terms":terms((2,1),(0,"-1/2"))}])]:
        assert verify(r)["result"]["status"]==r["status"]

def test_forged_counterexample_with_recomputed_hash():
    r=falsify(terms((2,1),(0,-1)))
    r["counterexample"]["point"]=["1"]
    r["counterexample"]["claim_value"]="0"
    with pytest.raises(CertificateError,match="does not refute"):verify(resign(r))

@pytest.mark.parametrize("tamper",["missing_leaf","duplicate_leaf","wrong_bound","wrong_prune","wrong_gap","wrong_incumbent","wrong_flag","wrong_request_hash"])
def test_forged_optimization(tamper):
    r=opt(terms((2,1),(1,-1)))
    if tamper=="missing_leaf":r["certificate_leaves"].pop()
    elif tamper=="duplicate_leaf":r["certificate_leaves"].append(deepcopy(r["certificate_leaves"][0]))
    elif tamper=="wrong_bound":r["certificate_leaves"][0]["objective_bounds_transformed"]=["0","0"]
    elif tamper=="wrong_prune":
        leaf=next(l for l in r["certificate_leaves"] if Fraction(l["objective_bounds_transformed"][0])<Fraction(r["best_feasible_objective"]))
        leaf["classification"]="cannot_improve_incumbent"
    elif tamper=="wrong_gap":r["absolute_optimality_gap"]="0"
    elif tamper=="wrong_incumbent":r["best_feasible_point"]=["2"]
    elif tamper=="wrong_flag":r["mathematical_optimum_certified"]=True
    else:r["request_sha256"]="0"*64
    with pytest.raises(CertificateError):verify(resign(r))

def test_forged_proof():
    r=falsify(terms((1,1),(2,-1)))
    for leaf in r["certificate_leaves"]:leaf["classification"]="claim_enclosed_true"
    r["status"]="property_proved_on_declared_domain"
    r["conditional_mathematical_proof"]=True
    r["search"]["complete_partition_certificate"]=True
    with pytest.raises(CertificateError,match="Unproved leaf"):verify(resign(r))

def test_integrity_and_json_strictness():
    r=opt();r["status"]="changed"
    with pytest.raises(CertificateError,match="checksum"):verify(r)
    with pytest.raises(CertificateError):json.loads('{"a":1,"a":2}',object_pairs_hook=unique_object)
    with pytest.raises(CertificateError):json.loads('NaN',parse_constant=reject_constant)

def test_proof_on_degenerate_box():
    r=find({"domain":[["1","1"],["0","1"]],"assumptions":[],"claim":{"relation":"ge","terms":[{"powers":[0,2],"coefficient":"1"}]}})
    assert verify(r)["result"]["mathematical_proof"]
