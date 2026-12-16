from collections import Counter,defaultdict
import pytest
from super_professeur.sapiens_v7_corpus import generate,audit,exclusions
from super_professeur.sapiens_v4_balanced import normalize
from super_professeur.sapiens_v6_methods import grade_method
from super_professeur.sapiens_v7_exploration import plan
from super_professeur.sapiens_v6_r1_approval import PLAN_SHA

def test_full_corpus_and_balance():
    rows=generate();r=audit(rows)
    assert r["examples"]==224 and r["methods"]==192 and r["groups"]==56
    assert r["languages"]=={"en":112,"fr":112}
    assert r["unknown_targets"]==16
    assert all(r["split"]=="train" for r in rows)
    assert all(grade_method(r,r["chosen"])["correct"] for r in rows if r["kind"]=="method")

def test_pairs_and_distractors():
    groups=defaultdict(list)
    for r in generate():groups[r["group"]].append(r)
    for g in groups.values():
        assert len(g)==4
        if g[0]["family"]=="uncertainty":
            assert Counter(r["chosen"]=="UNKNOWN" for r in g)=={True:2,False:2}
        else:
            assert len({r["expected"] for r in g})==1
            assert all(len(r["unused_quantities"])==1 for r in g)
            for lang in ("en","fr"):
                a,b=[r for r in g if r["language"]==lang]
                assert a["expression"]!=b["expression"]

def test_exclusions_and_immutability():
    e=exclusions();rows=generate()
    assert not {normalize(r["question"]) for r in rows}&e["questions"]
    assert not {normalize(r["prompt"]) for r in rows}&e["prompts"]
    rows[0]["chosen"]="BAD"
    with pytest.raises(ValueError):audit(rows)
    assert generate()[0]["chosen"]!="BAD"

def test_does_not_change_policy_experiment():
    p=plan()
    assert p["parent_plan_sha256"]==PLAN_SHA
    assert p["execution_authorized"] is False and not audit(generate())["changes_policy_pilot"]
