import pytest

from super_professeur.sapiens_curriculum_v3 import generate
from super_professeur.sapiens_contrastive_v3 import (
    canonical_train, pair_encodings, contrast_objective, completion_nll,
)


class Tokenizer:
    eos_token_id=2
    pad_token_id=0

    def apply_chat_template(self,messages,**kwargs):
        return [3,4,5]

    def encode(self,text,**kwargs):
        return [ord(c)+10 for c in text]


def test_only_training_rows():
    splits=generate()
    assert canonical_train(splits["train"])["counts"]["train"]==704
    with pytest.raises(ValueError):
        canonical_train(splits["validation"])
    with pytest.raises(ValueError):
        canonical_train(splits["train"]+[splits["transfer"][0]])


def test_pair_masks_prompt_and_preserves_eos():
    row=generate()["train"][-1]
    (p,pl),(n,nl)=pair_encodings(Tokenizer(),row)
    assert p[:3]==n[:3]==[3,4,5]
    assert pl[:3]==nl[:3]==[-100]*3
    assert pl[3:]==p[3:] and nl[3:]==n[3:]
    assert p[-1]==n[-1]==2
    assert p!=n


def test_collapsed_tokenization_is_rejected():
    class Collapsed(Tokenizer):
        def encode(self,text,**kwargs):return [7]
    with pytest.raises(ValueError):
        pair_encodings(Collapsed(),generate()["train"][0])


def test_numeric_objective_and_gradient():
    torch=pytest.importorskip("torch")
    chosen=torch.tensor([1.0,1.0],requires_grad=True)
    rejected=torch.tensor([2.0,1.0],requires_grad=True)
    loss,sft,contrast=contrast_objective(torch,chosen,rejected)
    assert sft.item()==pytest.approx(1)
    assert contrast.item()==pytest.approx(0.25)
    assert loss.item()==pytest.approx(1.0625)
    loss.backward()
    assert chosen.grad.tolist()==pytest.approx([0.5,0.625])
    assert rejected.grad.tolist()==pytest.approx([0,-0.125])


def test_invalid_losses():
    torch=pytest.importorskip("torch")
    for a,b in [(torch.tensor([]),torch.tensor([])),
                (torch.tensor([1.]),torch.tensor([1.,2.])),
                (torch.tensor([float("nan")]),torch.tensor([1.]))]:
        with pytest.raises(ValueError):contrast_objective(torch,a,b)


def test_completion_nll_masks_padding_and_prompt():
    torch=pytest.importorskip("torch")
    class Uniform:
        def __call__(self,input_ids,**kwargs):
            from types import SimpleNamespace
            return SimpleNamespace(logits=torch.zeros(*input_ids.shape,8))
    batch=[([1,3,4,2],[-100,-100,4,2]),([1,5,2],[-100,5,2])]
    loss=completion_nll(Uniform(),torch,batch,0,"cpu")
    import math
    assert loss.tolist()==pytest.approx([math.log(8),math.log(8)])
