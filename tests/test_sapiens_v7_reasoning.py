import os
from pathlib import Path
import pytest
from super_professeur.sapiens_v7_reasoning import expression_features,diagnose_development,diagnose_method,transitions,analyze
from super_professeur.sapiens_v6_retention import probes

def test_quantity_and_operation_diagnostics():
    q="There are 3 boxes of 5 items and 7 spare items."
    correct=expression_features("N1*N2","N1*N2",q)
    assert correct["executable"] and correct["numeric_matches_reference"]
    wrong=expression_features("N1+N2","N1*N2",q)
    assert wrong["quantity_set_matches"] and not wrong["operation_sequence_matches"]
    wrong=expression_features("N1*N3","N1*N2",q)
    assert not wrong["quantity_set_matches"]
    assert not expression_features("N9","N1*N2",q)["executable"]

def test_numeric_and_abstention():
    assert diagnose_development({"kind":"rational"},"not numeric",False)["category"]=="invalid_numeric_answer"
    assert diagnose_development({"kind":"rational"},"3/4",False)["category"]=="wrong_numeric_answer"
    assert diagnose_development({"kind":"exact","expected":"UNKNOWN"},"42",False)["category"]=="abstention_failure"

def test_method_strict_not_repaired():
    r=probes()[0]
    assert diagnose_method(r,r["chosen"])["strict_correct"]
    x=diagnose_method(r,r["expression"])
    assert not x["strict_correct"] and x["category"]=="numeric_expression_but_missing_format"

def test_transitions_reject_missing_case():
    with pytest.raises(ValueError):transitions({"a":{}},{})
    r={"suite":"development","category":"invalid_expression"}
    s={"suite":"development","category":"strict_correct"}
    assert transitions({"a":r},{"a":s})==[{"suite":"development","from":"invalid_expression","to":"strict_correct","count":1}]

def test_real_reasoning_archive():
    root=os.environ.get("V7_REAL_ARCHIVES")
    if not root:pytest.skip("Dedicated read-only archive CI")
    root=Path(root)
    r=analyze(root/"r2.zip",root/"v3.zip",root/"r1.zip")
    assert r["diagnosed_observations"]==608
    for checks in r["arms"].values():
        for c in checks:
            assert c["summary"]["strict_correct"].get("development")==10
            assert c["summary"]["strict_correct"].get("methods",0)==0
            assert sum(x["count"] for x in c["transitions_from_baseline"])==76
    assert r["development_answers_exported"] is False
    print("V7_REASONING_AUDIT_OK")
