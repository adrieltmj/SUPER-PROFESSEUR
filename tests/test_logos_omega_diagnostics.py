import pytest
from super_professeur.logos_omega_foundation import suite
from super_professeur.logos_omega_diagnostics import analyze,compare

def test_error_taxonomy_and_unknowns():
    rows=[r for r in suite()["development"] if r["domain"]=="mean" and r["language"]=="fr"]
    p={rows[0]["id"]:rows[0]["expected"],rows[1]["id"]:"-99999",rows[2]["id"]:"not a number",rows[3]["id"]:""}
    r=analyze(p)
    c=r["cells"]["mean:fr"]
    assert c=={"unobserved":96,"empty_output":1,"invalid_format":1,"wrong_value":1,"correct":1}
    assert r["priorities"]["mean:fr"]["correctness_on_observed"]==.25
    assert r["priorities"]["mean:fr"]["correctness_on_parsed"]==.5
    assert r["priorities"]["mean:en"]["suggested_focus"]=="collect_evidence"
    assert not r["causal_diagnosis"] and not r["uses_audit_for_training"]

def test_format_improvement_is_not_learning_gain():
    row=suite()["development"][0]
    b={row["id"]:"not a number"}
    a={row["id"]:"-99999"}
    r=compare(b,a)
    assert r["newly_parseable_wrong"]==1 and r["gains"]==r["losses"]==0
    assert compare(a,{row["id"]:row["expected"]})["gains"]==1
    with pytest.raises(ValueError):compare(b,{})
    with pytest.raises(ValueError):analyze({suite()["audit"][0]["id"]:"1"})
    with pytest.raises(ValueError):analyze({row["id"]:None})
