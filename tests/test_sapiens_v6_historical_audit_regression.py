"""Regression tests for exact historical audit matching; no model or optimizer."""
import json
import os
from pathlib import Path
import pytest
from super_professeur.sapiens_curriculum import digest
from super_professeur.sapiens_v6_error_audit import tier_counts,audit_differences,verify_historical_audit,audit_experiment
from super_professeur.sapiens_v6_r1_approval import verified_preflight,PLAN_SHA,REPORT_SHA,TRAINING_ENABLED

def test_integer_keys_caused_false_rejection(monkeypatch,tmp_path):
    import super_professeur.sapiens_v6_error_audit as mod
    monkeypatch.setattr(mod,"tier",lambda r:r)
    old={"training_feedback":[{"tier_counts":{0:66,1:26}},{"tier_counts":{1:92}}],
         "remaining_tiers":{1:5,2:179}}
    expected=json.loads(json.dumps(old))
    assert old!=expected and digest(old)==digest(expected)
    fixed={"training_feedback":[{"tier_counts":tier_counts([0]*66+[1]*26)},
                                {"tier_counts":tier_counts([1]*92)}],
           "remaining_tiers":tier_counts([1]*5+[2]*179)}
    assert fixed==expected
    verify_historical_audit(expected,fixed,tmp_path)
    check=json.loads((tmp_path/"historical-audit-check.json").read_text())
    assert check["matched"] is True and check["differences"]==[]
    assert check["expected_sha256"]==check["actual_sha256"]

@pytest.mark.parametrize("altered",[
    {"tiers":{"0":65,"1":26},"steps":92,"unchanged":True},
    {"tiers":{"0":66},"steps":92,"unchanged":True},
    {"tiers":{"0":66,"1":26,"2":0},"steps":92,"unchanged":True},
    {"tiers":{"0":66,"1":26},"steps":92.0,"unchanged":True},
    {"tiers":{"0":66,"1":26},"steps":92,"unchanged":1},
    {"tiers":{0:66,1:26},"steps":92,"unchanged":True},
])
def test_real_divergences_still_rejected(altered,tmp_path):
    expected={"tiers":{"0":66,"1":26},"steps":92,"unchanged":True}
    with pytest.raises(RuntimeError,match="Historical audit differs"):
        verify_historical_audit(expected,altered,tmp_path)
    check=json.loads((tmp_path/"historical-audit-check.json").read_text())
    assert check["matched"] is False and check["differences"]
    assert (tmp_path/"historical-audit.json").exists()

def test_list_order_preserved():
    assert audit_differences([1,2],[2,1])

def test_actual_archives_read_only(tmp_path):
    root=os.environ.get("R1_REAL_ARCHIVES")
    if not root:pytest.skip("Pinned real archive replay runs in dedicated read-only CI")
    root=Path(root)
    assert TRAINING_ENABLED is False
    prior=verified_preflight(root/"r1-diagnostic.zip",root/"v3-source.zip",PLAN_SHA,REPORT_SHA)
    actual=audit_experiment(root/"v3-source.zip",root/"v5-source.zip")
    verify_historical_audit(prior["source_audit"],actual,tmp_path)
    assert digest(actual)=="f2d38f6a90680bc77f24a03c3c907ec96a6c957fbf6468b91252dea3183d291c"
    print("REAL_AUDIT_REPLAY_MATCH",digest(actual))
