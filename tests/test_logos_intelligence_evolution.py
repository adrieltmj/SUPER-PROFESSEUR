from dataclasses import replace
import hashlib
import pytest
from super_professeur.athena_frontier_corpus import Example
from super_professeur.logos_intelligence_evolution import curriculum, paired_evaluation, generalization_gap

def example(i,difficulty=1,domain="math"):
    return Example(f"exercise {i}",str(i),domain,difficulty,f"family-{i}",
        "synthetic fixture","original","fixture reviewer","train")

def test_curriculum():
    corrective=[example(1,4),example(2,1),example(3,2),example(4,1,"logic")]
    replay=[example(10),example(11)]
    report=curriculum(corrective,replay)
    rows=report["records"]
    assert report["replay_count"]==2
    assert sorted(r.difficulty for r in corrective)==[r.difficulty for r in rows if r in corrective]
    assert len(set(r.prompt for r in rows))==len(rows)
    assert not report["training_authorized"]

def test_isolation():
    row=example(1)
    with pytest.raises(ValueError):
        curriculum([row],[row])
    with pytest.raises(ValueError):
        curriculum([row],[replace(example(2),split="test")])
    with pytest.raises(ValueError):
        curriculum([row],[example(2)],heldout_prompts=[row.prompt])

def records():
    return [dict(prompt_sha256=hashlib.sha256(str(i).encode()).hexdigest(),
        domain="math",expected="1",passed=i<20,error_kind=None) for i in range(40)]

def test_paired_gain():
    old=records()
    new=[dict(r,passed=True) for r in old]
    result=paired_evaluation(old,new,independent_review=True,heldout_verified=True,rollback_verified=True)
    assert result["gains"]==20 and result["losses"]==0
    assert result["paired_p_value"]<.05
    assert result["eligible_for_operator_review"]
    assert not result["automatic_release"]
    assert not paired_evaluation(old,new)["eligible_for_operator_review"]

def test_no_gain():
    old=records()
    result=paired_evaluation(old,old)
    assert result["paired_p_value"]==1 and not result["eligible_for_operator_review"]

def test_paired_identity():
    old=records()
    new=[dict(r) for r in old]
    new[0]["expected"]="2"
    with pytest.raises(ValueError):
        paired_evaluation(old,new)

def test_generalization_gap():
    assert generalization_gap(.95,.60)["review_required"]
    assert not generalization_gap(.90,.85)["review_required"]
    assert not generalization_gap(.95,.60)["memorization_proven"]
