import pytest
from super_professeur.sapiens_adaptive_training import corpus,quality,verify_historical
from super_professeur.sapiens_training import score

@pytest.fixture(scope="module")
def data():return corpus()

def test_corpus(data):
    train,sets=data
    assert len(train)==320
    assert {k:len(v) for k,v in sets.items()}=={"validation":48,"transfer":48,"fresh_transfer":48}
    assert len({r["question"] for r in train+sum(sets.values(),[])})==464
    assert not {r["chosen"] for r in train}&{r["chosen"] for r in sets["fresh_transfer"]}
    assert all(score(r["chosen"],r)["correct"] for r in train+sum(sets.values(),[]))

def test_balanced(data):
    train,sets=data
    assert sum(r["language"]=="fr" for r in train)==160

def fixture(n):
    return {"total":48,"completed":48,"correct":n,
            "records":[{"id":str(i),"correct":i<n} for i in range(48)]}

def test_quality():
    b={k:fixture(12) for k in ("validation","transfer","fresh_transfer")}
    a={k:fixture(40) for k in b}
    h={"after":{"validation":fixture(29),"transfer":fixture(12)}}
    assert quality(b,a,h)["pilot_quality_passed"]
    a["fresh_transfer"]=fixture(35)
    assert not quality(b,a,h)["pilot_quality_passed"]

def test_historical_regression():
    b={k:fixture(12) for k in ("validation","transfer","fresh_transfer")}
    a={k:fixture(40) for k in b}
    h={"after":{"validation":fixture(29),"transfer":fixture(12)}}
    a["validation"]["records"][20]["correct"]=False
    assert not quality(b,a,h)["pilot_quality_passed"]


def test_composition_holdout(data):
    from super_professeur.sapiens_adaptive_training import COMPOSITION, ORDER_COMPOSITION, build_group, SEED
    from super_professeur.sapiens_curriculum import generate
    train,sets=data
    extra=build_group(COMPOSITION,8,3,30,SEED+2,"train")
    extra+=build_group(ORDER_COMPOSITION,8,3,30,SEED+3,"train")
    assert len(extra)==64
    assert sum(r["language"]=="fr" for r in extra)==32
    assert all(score(r["chosen"],r)["correct"] for r in extra)
    heldout=sum(sets.values(),[])
    assert not {r["chosen"] for r in extra}&{r["chosen"] for r in heldout}
    assert not {r["question"] for r in extra}&{r["question"] for r in train+heldout}
    from super_professeur.sapiens_adaptive_training import effective_training
    effective,replay,composition=effective_training(train,sets)
    assert composition==extra
    from collections import Counter
    counts=Counter((r["family"],r["language"]) for r in replay)
    assert len(counts)==12 and min(counts.values())==10 and max(counts.values())==11
    assert sum(r["language"]=="fr" for r in replay)==64
    assert len({r["id"] for r in replay})==128
    assert sum(bool(r.get("rejected")) for r in effective)>320
    assert all(not score(r["rejected"],r)["correct"] for r in effective if r.get("rejected"))
    assert len({r["question"] for r in effective})==384
    assert not {r["question"] for r in effective}&{r["question"] for r in heldout}
    assert len(effective)==512
    assert not {r["id"] for r in effective}&{r["id"] for r in heldout}


def test_replay_rejects_heldout(data):
    from super_professeur.sapiens_adaptive_training import balanced_replay
    with pytest.raises(ValueError):balanced_replay(data[1]["validation"],1)

def test_completion_logprob():
    torch=pytest.importorskip("torch")
    from super_professeur.sapiens_training import completion_logprob
    logits=torch.tensor([[[0.,0.],[0.,0.],[0.,3.],[0.,0.]]],requires_grad=True)
    labels=torch.tensor([[-100,-100,-100,1]])
    value=completion_logprob(torch,logits,labels)
    assert value.shape==(1,)
    assert value.item()>-0.1
    value.sum().backward()
    assert logits.grad[0,2,1]>0
    assert logits.grad[0,0].abs().sum()==0


def test_order_contrast(data):
    from super_professeur.sapiens_adaptive_training import order_contrast, effective_training, ORDER_NEGATIVES
    effective,_,_=effective_training(*data)
    contrasts=[r for r in effective if r["chosen"] in ORDER_NEGATIVES and "rejected" in r]
    assert len(contrasts)>=180
    assert all(score(r["rejected"],r)["candidate"] and not score(r["rejected"],r)["correct"] for r in contrasts)
    assert all(score(r["chosen"],r)["correct"] for r in contrasts)
    with pytest.raises(ValueError):order_contrast(data[1]["fresh_transfer"][0])
