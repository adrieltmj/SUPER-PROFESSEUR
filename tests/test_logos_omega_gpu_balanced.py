from collections import Counter
import pytest
from super_professeur.logos_omega_gpu_balanced import balanced_selection,recipe_config,RECIPE
from super_professeur.logos_omega_data import protected_keys
from super_professeur.logos_omega_foundation import DOMAINS,digest

def test_balanced_recipe_is_deterministic_and_interleaved():
    s=balanced_selection()
    rows=s["rows"]
    assert len(rows)==72 and len({r["id"] for r in rows})==72
    assert s["curriculum_sha256"]==digest(rows)==balanced_selection()["curriculum_sha256"]
    assert set(Counter((r["topic"],r["language"],r["level"]) for r in rows).values())=={2}
    for i in range(0,72,6):
        assert {r["topic"] for r in rows[i:i+6]}==set(DOMAINS)
    for i in (0,36):
        assert len({(r["topic"],r["language"],r["level"]) for r in rows[i:i+36]})==36
    assert not ({r["canonical_problem_id"] for r in rows}&protected_keys())
    assert not s["reserved_used_for_selection"]
    assert not s["audit_used_for_selection"]

def test_recipe_learning_rates():
    assert recipe_config(RECIPE)["learning_rate"]==recipe_config("original-v1")["learning_rate"]/5
    with pytest.raises(ValueError):recipe_config("unapproved")
