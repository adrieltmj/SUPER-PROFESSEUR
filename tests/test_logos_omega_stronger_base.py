import pytest
from super_professeur.logos_omega_stronger_base import MODEL,score,decision
from super_professeur.logos_omega_pretrained_pilot import partitions
from super_professeur.sapiens_cpu import MODELS

def test_stronger_base_threshold():
    assert MODEL in MODELS
    assert decision({"total":12,"strict_correct":2})=="stop_insufficient_diagnostic"
    d={"total":12,"strict_correct":3}
    assert decision(d)=="evaluate_reserved"
    assert decision(d,{"total":12,"strict_correct":2})=="reject_reserved"
    assert decision(d,{"total":12,"strict_correct":3})=="eligible_for_further_review"
    with pytest.raises(ValueError):decision({"total":11,"strict_correct":10})

def test_matched_score_recomputed():
    rows=partitions()["diagnostic"]
    records=[{"id":r["id"],"raw":r["expected"]} for r in rows]
    assert score(rows,records)=={"total":12,"strict_correct":12,"tolerant_correct":12}
    with pytest.raises(ValueError):score(rows,records[:-1])
