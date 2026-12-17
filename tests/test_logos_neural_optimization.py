import pytest
from super_professeur.athena_frontier_corpus import Example
from super_professeur.logos_neural_optimization import (
    sft_records, verified_rewards, group_advantages, retention_mix, Score, promotion_gate
)

def test_sft_train_only():
    train=Example("2+2?","4","math",1,"addition","fixture","original","reviewer","train")
    test=Example("3*3?","9","math",1,"multiply","fixture","original","reviewer","test")
    result=sft_records([train,test])
    assert len(result["records"])==1
    assert result["records"][0]["messages"][1]["content"]=="4"
    assert not result["training_authorized"]

def test_rewards_and_advantages():
    rewards=verified_rewards(["4","5"],"4",lambda a,b:a==b)
    assert rewards==[1.0,0.0]
    assert group_advantages(rewards)==[1.0,-1.0]
    assert group_advantages([1,1])==[0,0]

def test_invalid_rewards():
    with pytest.raises(ValueError):
        verified_rewards(["4","5"],"4",lambda a,b:1)
    with pytest.raises(ValueError):
        group_advantages([float("nan"),1])

def test_retention():
    assert retention_mix([1,2,3],[4],replay_fraction=.25)==[1,2,3,4]
    with pytest.raises(ValueError):
        retention_mix([1,2,3],[4],replay_fraction=.5)

def test_gate():
    baseline={"logic":Score(70,100),"math":Score(70,100)}
    candidate={"logic":Score(80,100),"math":Score(75,100)}
    kwargs=dict(independent_review=True,rollback_verified=True,same_suite_verified=True)
    assert promotion_gate(baseline,candidate,**kwargs)["eligible_for_review"]
    assert not promotion_gate(baseline,candidate)["eligible_for_review"]
    assert not promotion_gate(baseline,candidate,critical_failures=1,**kwargs)["eligible_for_review"]
    candidate["math"]=Score(65,100)
    assert not promotion_gate(baseline,candidate,**kwargs)["eligible_for_review"]

def test_insufficient_evaluation():
    with pytest.raises(ValueError):
        Score(5,6).rate()
