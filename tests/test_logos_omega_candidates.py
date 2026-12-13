from super_professeur.logos_omega_candidates import CANDIDATES,ALLOWED_LICENSES
from super_professeur.logos_omega_screen import screening_cases
from super_professeur.sapiens_cpu import MODELS

def test_candidate_protocol():
    assert len(CANDIDATES)==2
    assert set(CANDIDATES.values())<=set(MODELS)
    assert ALLOWED_LICENSES=={"apache-2.0","mit"}
    rows=screening_cases()
    assert len(rows)==24
    assert all(r["split"]=="development" and not r["training_eligible"] for r in rows)
