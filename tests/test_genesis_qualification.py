from super_professeur.genesis_qualification import audit,DOMAINS
from super_professeur.genesis_certificates import checksum

def test_internal_qualification_and_readiness_separation():
    r=audit()
    assert r["internal_regression_gate_passed"],r["domains"]
    assert r["internal_domains_passed"]==r["internal_domains_total"]==9
    assert r["checks_passed"]==r["checks_total"]==32
    assert not r["technical_pilot_ready"] and not r["neural_quality_qualified"]
    assert not r["independent_validation"] and not r["automatic_promotion"]
    assert checksum({k:v for k,v in r.items() if k!="sha256"})==r["sha256"]

def test_failure_is_not_hidden(monkeypatch):
    def error():raise RuntimeError("simulated failure")
    monkeypatch.setattr("super_professeur.genesis_qualification.DOMAINS",(("broken",error),("success",lambda:{"ok":True})))
    r=audit()
    assert not r["internal_regression_gate_passed"]
    assert r["internal_domains_passed"]==1 and r["internal_domains_total"]==2
    assert r["domains"][0]["error_type"]=="RuntimeError"
    assert not r["technical_pilot_ready"]
