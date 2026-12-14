import pytest
from super_professeur.logos_omega_candidate_v2 import MODEL,summary
from super_professeur.logos_omega_pretrained_pilot import partitions
from super_professeur.sapiens_cpu import MODELS
from super_professeur.logos_omega_system import MODELS as TRAIN_MODELS

def test_matched_candidate_protocol():
    assert MODEL in MODELS and MODEL in TRAIN_MODELS
    g=partitions()
    r={s:[{"id":x["id"],"raw":x["expected"],"correct":False} for x in rows] for s,rows in g.items()}
    score=summary(g,r)
    assert score["diagnostic"]["correct"]==score["reserved"]["correct"]==12
    assert len(score["reserved"]["domains"])==6
    r["reserved"].pop()
    with pytest.raises(ValueError,match="Incomplete"):
        summary(g,r)
