import pytest
from super_professeur.logos_omega_knowledge_bridge import lesson_request
from super_professeur.logos_teacher_bridge import receive

def test_verified_teacher_context():
    r=lesson_request("energy of motion",language="en",examples=4)
    assert r["status"]=="verified_template_lessons"
    assert r["concept_id"]=="kinetic_energy"
    assert len(r["lessons"])==4
    assert all(x["topic"]=="kinetic_energy" and x["language"]=="en" and x["split"]=="train" for x in r["lessons"])
    assert receive(r["packet"])["accepted"]==r["lessons"]
    assert not r["training_performed"]
    assert not r["automatic_promotion"]

def test_no_unsupported_transmission():
    for query in ("photosynthesis","énergie cinétique et loi d'Ohm"):
        r=lesson_request(query)
        assert r["packet"] is None and not r["lessons"]
    assert lesson_request("unit conversion")["status"]=="context_only"
    with pytest.raises(ValueError):
        lesson_request("energy of motion",examples=9)
