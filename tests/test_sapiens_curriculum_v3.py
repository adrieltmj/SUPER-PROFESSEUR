from collections import Counter, defaultdict
from copy import deepcopy

import pytest

from super_professeur.sapiens_curriculum import generate as v1
from super_professeur.sapiens_curriculum_v2 import generate as v2
from super_professeur.sapiens_curriculum_v3 import generate, validate
from super_professeur.sapiens_indexed import inspect


@pytest.fixture(scope="module")
def corpus():
    return generate()


def test_canonical_counts(corpus):
    manifest=validate(corpus)
    assert manifest["counts"]=={"train":704,"validation":96,"transfer":48}
    assert len(manifest["corpus_sha256"])==64
    assert not manifest["training_performed"]
    assert not manifest["independent_semantic_review"]


def test_history_is_preserved(corpus):
    assert corpus["train"][:448]==v2()["train"]
    historical={r["question"] for source in (v1(),v2())
                for split in ("validation","transfer") for r in source[split]}
    assert historical.isdisjoint(r["question"] for r in corpus["train"])


@pytest.mark.parametrize("split,n", [("train",128),("validation",48)])
def test_contrast_pairs(corpus,split,n):
    pairs=defaultdict(list)
    for r in corpus[split]:
        if "pair_id" in r:pairs[r["pair_id"]].append(r)
    assert len(pairs)==n
    for first,second in pairs.values():
        assert first["values"]==second["values"]
        assert first["language"]==second["language"]
        assert first["chosen"]==second["rejected"]
        assert first["rejected"]==second["chosen"]
        assert first["expected"]!=second["expected"]
        assert first["rejected_answer"]==second["expected"]


def test_new_targets_and_heldout_families(corpus):
    assert not ({r["family"] for r in corpus["train"]}&{r["family"] for r in corpus["transfer"]})
    for split in ("validation","transfer"):
        assert Counter(r["language"] for r in corpus[split])=={"en":len(corpus[split])//2,"fr":len(corpus[split])//2}
    for r in corpus["train"][448:]+corpus["validation"]+corpus["transfer"]:
        assert inspect(r["chosen"],r["question"])["answer"]==r["expected"]
        assert inspect(r["rejected"],r["question"])["answer"]!=r["expected"]


def test_corrupted_label_rejected(corpus):
    changed=deepcopy(corpus)
    changed["train"][-1]["chosen"]="N1+N2"
    with pytest.raises(ValueError):validate(changed)
