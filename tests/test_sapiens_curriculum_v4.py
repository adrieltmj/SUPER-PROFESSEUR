from collections import Counter
from fractions import Fraction
import pytest
from super_professeur import sapiens_curriculum_v4 as v4
from super_professeur.sapiens_training import score


def test_role_mapping_respects_mentions():
    q,values,chosen,rejected,answer=v4.render(
        "{c} liters added after sharing {a} liters among {b} buckets.",
        {"a":120,"b":4,"c":7},"share_adjust",1)
    assert values==[7,120,4]
    assert chosen=="N2/N3+N1"
    assert rejected=="N2/N3-N1"
    assert answer==Fraction(37)


def test_balanced_new_cases_and_isolation():
    splits=v4.generate()
    manifest=v4.validate(splits)
    assert manifest["counts"]=={"train":1088,"validation":128}
    assert splits["train"][:704]==v4.v3()["train"]
    fresh=splits["train"][704:]+splits["validation"]
    assert len(fresh)==512
    history={r["question"] for g in (v4.v1,v4.v2,v4.v3)
             for rs in g().values() for r in rs}
    history.update(r["question"] for r in v4.diagnostic_rows(v4.diagnostics()))
    assert not history.intersection(r["question"] for r in fresh)
    assert len({r["question"] for r in fresh})==len(fresh)
    assert set(Counter(r["pair_id"] for r in fresh).values())=={2}
    for r in fresh:
        assert score(r["chosen"],r)["correct"]
        assert score(r["rejected"],r)["candidate"]
        assert not score(r["rejected"],r)["correct"]
    assert all(r["variant"]<3 for r in splits["train"][704:])
    assert all(r["variant"]==3 for r in splits["validation"])
    assert not manifest["independent_semantic_review"]


def test_relabelled_cases_rejected():
    splits=v4.generate()
    splits["train"].append(splits["validation"][0])
    with pytest.raises(ValueError):v4.validate(splits)
