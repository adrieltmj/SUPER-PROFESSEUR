import hashlib
import sqlite3
import pytest
from super_professeur.logos_omega_knowledge import Knowledge,graph,learning_path,retrieve

def claim(statement="A bounded claim",url="https://example.org/source",excerpt="Example passage"):
    return {"concept":"kinetic_energy","statement":statement,"language":"fr",
            "source_url":url,"excerpt":excerpt,"source_sha256":hashlib.sha256(excerpt.encode()).hexdigest(),
            "claim_key":"classical_energy"}

def test_graph_and_retrieval():
    g=graph()
    assert len(g)==9
    path=learning_path("kinetic_energy")
    assert path[-1]=="kinetic_energy"
    assert path.index("rational_number")<path.index("physical_units")
    assert retrieve("énergie cinétique")[0]["concept"]["id"]=="kinetic_energy"
    assert not retrieve("unknown-token-xyz")
    g["integer_arithmetic"]["prerequisites"]=["kinetic_energy"]
    with pytest.raises(ValueError,match="graph"):
        learning_path("kinetic_energy",g)

def test_quarantine_version_and_conflict(tmp_path):
    k=Knowledge(tmp_path/"claims.db")
    a=k.submit(claim())
    assert a["status"]=="quarantined" and not a["training_eligible"]
    assert k.submit(claim())["id"]==a["id"]
    k.review(a["id"],operator="local reviewer",notes="Review recorded")
    b=k.submit(claim("Revised statement"),previous=a["id"])
    assert b["previous"]==a["id"]
    assert len(k.inspect("kinetic_energy","classical_energy")["active_reviewed"])==1
    k.review(b["id"],operator="local reviewer",notes="Review recorded")
    c=k.submit(claim("Different statement","https://example.net/source"))
    k.review(c["id"],operator="local reviewer",notes="Review recorded")
    r=k.inspect("kinetic_energy","classical_energy")
    assert len(r["claims"])==3
    assert len(r["active_reviewed"])==2
    assert r["possible_conflict"] and not r["trusted_retrieval"]
    assert not r["training_eligible"]

def test_provenance_bounds_and_tampering(tmp_path):
    k=Knowledge(tmp_path/"claims.db")
    with pytest.raises(ValueError,match="digest"):
        k.submit({**claim(),"source_sha256":"0"*64})
    with pytest.raises(ValueError,match="HTTPS"):
        k.submit(claim(url="file:///tmp/file"))
    a=k.submit(claim())
    with pytest.raises(ValueError,match="identity"):
        k.submit(claim(url="https://example.net/source"),previous=a["id"])
    with sqlite3.connect(k.path) as db:
        db.execute("UPDATE omega_claims SET body=replace(body,'A bounded claim','Altered claim')")
    with pytest.raises(ValueError,match="integrity"):
        k.inspect("kinetic_energy","classical_energy")
