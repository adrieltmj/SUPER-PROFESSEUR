import pytest
from collections import Counter
from super_professeur.sapiens_curriculum_v2 import generate
from super_professeur.sapiens_replay_v2 import prepare, MAX_EXTRA, summarize
from super_professeur.sapiens_generalization import generate as robustness

@pytest.fixture(scope="module")
def splits():return generate()

def report(rows, bad=False):
    return {"total":len(rows),"records":[{"id":r["id"],"completed":True,
            "output":"UNSUPPORTED" if bad else r["chosen"]} for r in rows]}

def test_matched_and_deterministic(splits):
    obs=report(splits["train"],True)
    a,b,m=prepare(obs)
    obs["records"].reverse()
    assert prepare(obs)==(a,b,m)
    assert len(a)==len(b)==MAX_EXTRA
    assert [(r["family"],r["language"]) for r in a]==[(r["family"],r["language"]) for r in b]
    assert len({r["id"] for r in a})==MAX_EXTRA
    assert all(r in splits["train"] for r in a+b)
    assert m["evaluation_examples_used"]==0

def test_only_observed_errors(splits):
    obs=report(splits["train"])
    for r in obs["records"][:5]:r.update(output="UNSUPPORTED",correct=True)
    a,b,m=prepare(obs)
    assert len(a)==len(b)==4
    assert {r["id"] for r in a}<={r["id"] for r in splits["train"][:5]}

@pytest.mark.parametrize("kind",["holdout","duplicate","offline","perfect"])
def test_fail_closed(splits,kind):
    obs=report(splits["train"],kind!="perfect")
    if kind=="holdout":obs["records"][0]["id"]=splits["transfer"][0]["id"]
    if kind=="duplicate":obs["records"][0]["id"]=obs["records"][1]["id"]
    if kind=="offline":obs["records"][0].update(completed=False,output="")
    with pytest.raises(ValueError):prepare(obs)

def test_comparative_gate(splits):
    suites={"validation":splits["validation"],"transfer":splits["transfer"],"robustness":robustness()}
    weak={k:report(v,True) for k,v in suites.items()}
    strong={k:report(v) for k,v in suites.items()}
    result=summarize(weak,weak,strong,suites)
    assert result["targeted_pilot_passed"] and not result["automatic_promotion"]
    assert not summarize(weak,strong,strong,suites)["targeted_pilot_passed"]
