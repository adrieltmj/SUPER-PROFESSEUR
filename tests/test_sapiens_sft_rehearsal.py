import json
from types import SimpleNamespace
import pytest
from super_professeur.sapiens_sft_rehearsal import encode,batch_order,readiness,attach,optimizer_for,step,checkpoint,restore,tensor_digest,partition

class FakeTokenizer:
    eos_token_id=1
    def apply_chat_template(self,messages,tokenize,add_generation_prompt):
        prefix=[2,3]
        if add_generation_prompt:return prefix
        return prefix+[ord(c)+10 for c in messages[-1]["content"]]+[1,4]
    def decode(self,tokens,skip_special_tokens=False):
        return "".join(chr(t-10) for t in tokens)

def row():
    return {"partition":"train","prompt":"question","completion":{"tool":"abstain","arguments":{},"result":{}}}

def test_completion_only_eos_and_round_trip():
    ids,labels=encode(FakeTokenizer(),row())
    assert labels[:2]==[-100,-100] and ids[2:]==labels[2:]
    assert ids[-1]==1
    assert json.loads(FakeTokenizer().decode(ids[2:-1]))==row()["completion"]
    assert not readiness()["technical_pilot_ready"] and not readiness()["full_training_enabled"]

@pytest.mark.parametrize("case",["reserved","overflow","bad_prefix","missing_eos"])
def test_reject_invalid_encoding(case):
    r=row();tok=FakeTokenizer()
    if case=="reserved":r["partition"]="transfer"
    elif case=="overflow":r["completion"]["result"]["text"]="x"*3000
    elif case=="bad_prefix":
        tok.apply_chat_template=lambda messages,tokenize,add_generation_prompt:[2] if add_generation_prompt else [3,1]
    else:tok.eos_token_id=99
    with pytest.raises(ValueError):encode(tok,r)

def test_rehearsal_order_and_budget():
    rows=list(range(40))
    a,b=batch_order(rows,0),batch_order(rows,1)
    assert len(a)==len(b)==8 and not set(a)&set(b)
    assert a==batch_order(rows,0)
    with pytest.raises(ValueError):batch_order(rows,2)

def test_tiny_real_gradient_and_optimizer_restart(tmp_path):
    torch=pytest.importorskip("torch");pytest.importorskip("safetensors")
    from torch import nn
    class Tiny(nn.Module):
        def __init__(self):
            super().__init__();self.embedding=nn.Embedding(16,8)
            self.q_proj=nn.Linear(8,8,bias=False);self.v_proj=nn.Linear(8,16,bias=False)
        def forward(self,input_ids,attention_mask,labels,use_cache):
            out=self.v_proj(self.q_proj(self.embedding(input_ids)))
            loss=nn.functional.cross_entropy(out[:,:-1].reshape(-1,16),labels[:,1:].reshape(-1),ignore_index=-100)
            return SimpleNamespace(loss=loss)
    torch.manual_seed(7);m=Tiny()
    original={n:p.detach().clone() for n,p in m.named_parameters()}
    attach(m,expected_projections=2);o=optimizer_for(m)
    encoded=[([2,3,4+i%5,1],[-100,-100,4+i%5,1]) for i in range(16)]
    r=step(m,o,encoded,0)
    assert r["base_unchanged"] and r["adapter_changed"] and r["gradient_norm_before_clip"]>0
    save=checkpoint(m,o,encoded,tmp_path/"checkpoint",1)
    reference=step(m,o,encoded,1)
    restarted=Tiny();restarted.load_state_dict(original);attach(restarted,expected_projections=2);optimizer=optimizer_for(restarted)
    with pytest.raises(ValueError,match="commitment"):restore(restarted,optimizer,encoded,tmp_path/"checkpoint",expected_sha256="0"*64)
    assert restore(restarted,optimizer,encoded,tmp_path/"checkpoint",expected_sha256=save["sha256"])==1
    resumed=step(restarted,optimizer,encoded,1)
    assert reference["adapter_after_sha256"]==resumed["adapter_after_sha256"]
    assert reference["base_sha256"]==resumed["base_sha256"]
    assert reference["loss"]==resumed["loss"]
