"""Actual PyTorch forward/backward smoke, no external model or GPU required."""
from types import SimpleNamespace
import pytest
from super_professeur.sapiens_training import train,tensor_digest

def test_real_cpu_training_and_serialization(tmp_path):
    torch=pytest.importorskip("torch")
    safetensors=pytest.importorskip("safetensors.torch")
    class TinyTokenizer:
        eos_token_id=2
        pad_token_id=0
        def apply_chat_template(self,messages,tokenize,add_generation_prompt):
            return [1]+self.encode(messages[0]["content"],False)+[3]
        def encode(self,text,add_special_tokens):
            return [ord(c)%120+4 for c in text]
    class Tiny(torch.nn.Module):
        def __init__(self):
            super().__init__()
            self.embedding=torch.nn.Embedding(128,16)
            self.q_proj=torch.nn.Linear(16,16)
            self.v_proj=torch.nn.Linear(16,16)
            self.head=torch.nn.Linear(16,128)
        def forward(self,input_ids,attention_mask,labels,use_cache):
            x=self.embedding(input_ids)
            q=self.q_proj(x)
            v=self.v_proj(x)
            scores=q@q.transpose(-1,-2)/(16**.5)
            mask=torch.ones_like(scores,dtype=torch.bool).tril() & attention_mask[:,None,:].bool()
            hidden=torch.softmax(scores.masked_fill(~mask,-1e9),dim=-1)@v
            logits=self.head(hidden)
            loss=torch.nn.functional.cross_entropy(logits[:,:-1,:].reshape(-1,128),labels[:,1:].reshape(-1),ignore_index=-100)
            return SimpleNamespace(loss=loss)
    torch.manual_seed(123)
    student=SimpleNamespace(torch=torch,model=Tiny(),tokenizer=TinyTokenizer())
    rows=[{"prompt":f"Calculate {i}+1","chosen":f"Answer: {i+1}"} for i in range(1,33)]
    adapters,report=train(student,rows)
    assert report["optimizer_steps"]==8
    assert report["trainable_parameters"]==512
    assert report["frozen_parameters"]==4768
    assert report["weights_changed"] and report["base_unchanged"]
    assert report["adapter_before_sha256"]!=report["adapter_after_sha256"]
    assert report["base_before_sha256"]==report["base_after_sha256"]
    path=str(tmp_path/"adapter.safetensors")
    safetensors.save_file({n:p.detach().cpu().contiguous() for n,p in adapters.items()},path)
    assert tensor_digest(safetensors.load_file(path))==report["adapter_after_sha256"]
