from fractions import Fraction
import pytest
from collections import Counter
from super_professeur.sapiens_v5_generalization import generate,validate,oracle,corrective_corpus
from super_professeur.sapiens_v5_adaptive import AdaptiveSchedule
from super_professeur.sapiens_v4_balanced import normalize

def test_oracles():
    assert oracle("shared_remainder",(20,8,4,6,9))==4
    assert oracle("net_rate",(20,8,4,6,9))==54
    assert oracle("weighted_mean",(2,5,3,9,7))==Fraction(37,5)
    assert oracle("discount_fee",(20,8,25,6,9))==126
    with pytest.raises(ValueError):oracle("weighted_mean",(2,5,3,5,7))

def test_contrastive_groups():
    rows=generate()
    report=validate(rows)
    assert report["languages"]=={"en":88,"fr":88}
    assert set(report["variants"].values())=={44}
    rows[0]["expected"]="0"
    with pytest.raises(ValueError):validate(rows)
    assert validate(generate())==report

def test_combined_budget_and_scheduler():
    rows=corrective_corpus()
    assert len(rows)==len({normalize(r["prompt"]) for r in rows})==368
    assert Counter(r["language"] for r in rows)=={"en":184,"fr":184}
    schedule=AdaptiveSchedule(rows)
    first=schedule.next_block()
    assert len(first)==46
    assert all(len(b)==4 and sum(r["source"]=="corrective" for r in b)==2 for b in first)
