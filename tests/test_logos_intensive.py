import pytest
from super_professeur.logos_intensive import normalize, prompt, subset
from super_professeur.logos_adaptive import _answer, plan
from super_professeur.logos_teacher import pack_curriculum, verified_examples

def test_short_answer_normalization():
    assert normalize("Réponse : 12,5 J.")=="12.5 J"
    assert normalize("x = 24.")=="24"
    assert normalize("Answer: 4/7")=="4/7"
    assert _answer(normalize("The answer could be 3 or 4."),"mean") is None

def test_split_and_prompt():
    dev,transfer=subset("validation"),subset("transfer")
    assert len(dev)==len(transfer)==16
    assert not ({r["id"] for r in dev}&{r["id"] for r in transfer})
    chosen=plan({r["id"]:r["expected"] for r in dev},96)["selected"]
    assert len(chosen)==96
    assert all(r["split"]=="train" for r in chosen)
    assert not ({r["id"] for r in chosen}&{r["id"] for r in dev+transfer})
    for r in chosen:
        assert r["prompt"] in prompt(r)
        assert ("finale" if r["language"]=="fr" else "final value") in prompt(r)

def test_epoch_bounds_without_torch():
    from super_professeur.sapiens_training import train
    for epochs in (0,5,True):
        with pytest.raises(ValueError):
            train(None,[],epochs=epochs)
