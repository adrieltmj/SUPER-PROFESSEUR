from super_professeur.logos_omega_pretrained_pilot import partitions,prompt,compare
from super_professeur.logos_omega_data import protected_keys
import pytest

def test_matched_pilot_and_reserved_partition():
    groups=partitions()
    assert len(groups["diagnostic"])==len(groups["reserved"])==12
    assert not ({r["id"] for r in groups["diagnostic"]}&{r["id"] for r in groups["reserved"]})
    for rows in groups.values():
        assert len({(r["domain"],r["language"]) for r in rows})==12
        assert all(r["split"]=="development" for r in rows)
        assert all(("Réponse :" if r["language"]=="fr" else "Answer:") in prompt(r) for r in rows)

def test_recompute_paired_results():
    groups=partitions()
    before={s:[{"id":r["id"],"raw":"","correct":True} for r in rows] for s,rows in groups.items()}
    after={s:[{"id":r["id"],"raw":r["expected"],"correct":False} for r in rows] for s,rows in groups.items()}
    result=compare(groups,before,after)
    assert result["reserved"]["before"]==0 and result["reserved"]["after"]==12
    assert result["diagnostic"]["gains"]==12
    after["reserved"].reverse()
    with pytest.raises(ValueError,match="Mismatched"):
        compare(groups,before,after)
