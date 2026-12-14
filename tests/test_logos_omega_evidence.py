import hashlib
import pytest
from super_professeur.logos_omega_evidence import audit,check_evidence

def item(host="example.org",statement="A scoped statement",text="Document: evidence passage."):
    excerpt="evidence passage"
    raw=text.encode()
    return {"claim":{"concept":"kinetic_energy","claim_key":"formula","language":"fr",
                     "statement":statement,"source_url":"https://"+host+"/doc",
                     "excerpt":excerpt,"source_sha256":hashlib.sha256(excerpt.encode()).hexdigest()},
            "snapshot":raw,"captured_on":"2026-12-13","document_sha256":hashlib.sha256(raw).hexdigest()}

def test_snapshot_membership_and_no_trust():
    a=item()
    result=check_evidence(**a)
    assert result["snapshot_membership_verified"]
    assert result["character_offset"]==10
    assert not result["source_authenticity_verified"]
    assert not result["training_eligible"]
    with pytest.raises(ValueError,match="digest"):
        check_evidence(**{**a,"snapshot":b"altered"})
    with pytest.raises(ValueError,match="absent"):
        check_evidence(**item(text="Other document"))

def test_agreement_is_not_independent_verification():
    a=item()
    b=item("example.net",text="Second document: evidence passage.")
    r=audit([a,b])
    assert r["multiple_distinct_snapshots"] and r["literal_agreement"]
    assert not r["independent_sources_verified"] and not r["truth_verified"]
    assert not r["training_eligible"]
    mirror=item("example.net")
    assert not audit([a,mirror])["multiple_distinct_snapshots"]
    b["claim"]["statement"]="Different claim"
    assert audit([a,b])["possible_conflict"]
    with pytest.raises(ValueError,match="Duplicate"):
        audit([a,a])

def test_bad_dates_and_scope():
    a=item()
    with pytest.raises(ValueError):
        check_evidence(**{**a,"captured_on":"2026-02-30"})
    b=item("example.net")
    b["claim"]["claim_key"]="other"
    with pytest.raises(ValueError,match="same scoped"):
        audit([a,b])
