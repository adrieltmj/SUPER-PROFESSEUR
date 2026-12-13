import pytest
from super_professeur.sapiens_neural_contrastive import paired_loss,quality,preflight

def test_paired_loss_prefers_correct_order_and_penalizes_bias():
    torch=pytest.importorskip("torch")
    good=torch.tensor([[2.,0.],[0.,2.]],requires_grad=True)
    bad=torch.tensor([[0.,2.],[2.,0.]])
    biased=torch.tensor([[4.,0.],[2.,0.]])
    loss=paired_loss(good,torch)
    assert loss<paired_loss(bad,torch) and loss<paired_loss(biased,torch)
    loss.backward()
    assert torch.isfinite(good.grad).all() and good.grad[0,0]<0 and good.grad[1,1]<0
    with pytest.raises(ValueError):paired_loss(torch.zeros(3,2),torch)
    with pytest.raises(RuntimeError):paired_loss(torch.tensor([[float("nan"),0.],[0.,0.]]),torch)

def test_token_budget():
    class Tokenizer:
        def encode(self,text,add_special_tokens=False):return [ord(text)]
        def apply_chat_template(self,*args,**kwargs):return [1]*513
    with pytest.raises(ValueError,match="512"):preflight(Tokenizer(),[{"prompt":"test"}])

def test_quality_rejects_regression_and_weak_adapter():
    def result(n):
        return {"pairs":27,"raw_both_correct":n,
                "records":[{"concept":str(i),"raw_both_correct":i<n,"symmetrized_correct":i<n} for i in range(27)]}
    r={name:{part:result(n) for part in ("validation","test","additional_holdout")}
       for name,n in (("base",0),("lexical",18),("dense",22),("adapter",21))}
    assert not quality(r)["experimental_gate_passed"]
    for part in r["adapter"]:r["adapter"][part]=result(23)
    assert quality(r)["experimental_gate_passed"]
    r["adapter"]["test"]=result(20)
    assert not quality(r)["experimental_gate_passed"]
