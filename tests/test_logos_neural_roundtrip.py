"""Integration tests on synthetic weights only; no external model downloads."""
import hashlib
import json
import math
import pytest
from super_professeur.logos_lora_pilot import train_adapter
from super_professeur.logos_sft_engine import train

def inventory(path):
    return {str(p.relative_to(path)):hashlib.sha256(p.read_bytes()).hexdigest()
            for p in path.rglob("*") if p.is_file()}

@pytest.fixture
def local_model(tmp_path):
    torch=pytest.importorskip("torch")
    pytest.importorskip("peft")
    pytest.importorskip("transformers")
    from transformers import GPT2Config, GPT2LMHeadModel, PreTrainedTokenizerFast
    from tokenizers import Tokenizer
    from tokenizers.models import WordLevel
    from tokenizers.pre_tokenizers import Whitespace
    torch.manual_seed(7)
    base=tmp_path/"base"
    vocab={word:i for i,word in enumerate(["[UNK]","[PAD]","[EOS]","user","assistant","two","plus","four","three","six"])}
    backend=Tokenizer(WordLevel(vocab,unk_token="[UNK]"))
    backend.pre_tokenizer=Whitespace()
    tok=PreTrainedTokenizerFast(tokenizer_object=backend,unk_token="[UNK]",pad_token="[PAD]",eos_token="[EOS]")
    tok.chat_template="{% for m in messages %}{{ m['role'] + ' ' + m['content'] + ' ' }}{% if m['role'] == 'assistant' %}{{ eos_token }}{% endif %}{% endfor %}{% if add_generation_prompt %}{{ 'assistant ' }}{% endif %}"
    model=GPT2LMHeadModel(GPT2Config(vocab_size=len(vocab),n_positions=64,n_embd=16,n_layer=1,n_head=2,bos_token_id=2,eos_token_id=2,pad_token_id=1,resid_pdrop=0.,embd_pdrop=0.,attn_pdrop=0.))
    model.save_pretrained(base,safe_serialization=True)
    tok.save_pretrained(base)
    records=[{"messages":[{"role":"user","content":q},{"role":"assistant","content":a}]} for q,a in [("two plus two","four"),("three plus three","six")]]
    data=tmp_path/"corpus.json"
    data.write_text(json.dumps(records),encoding="utf-8")
    return base,data,inventory(base),hashlib.sha256(data.read_bytes()).hexdigest()

def test_real_lora_roundtrip(tmp_path,local_model):
    torch=pytest.importorskip("torch")
    from transformers import AutoModelForCausalLM
    from peft import PeftModel
    from safetensors.torch import load_file
    base,data,manifest,digest=local_model
    out=tmp_path/"adapter"
    report=train_adapter(base,data,out,base_manifest=manifest,corpus_sha256=digest,
        targets=["c_attn"],rank=2,steps=2,seconds=120,allow_training=True)
    assert report["adapter_roundtrip"] and report["steps"]==2
    assert 0<report["trainable_parameters"]<report["total_parameters"]
    assert all(math.isfinite(x) for x in report["losses"])
    assert inventory(base)==manifest
    weights=load_file(out/"adapter_model.safetensors")
    assert any(torch.count_nonzero(v).item()>0 for k,v in weights.items() if "lora_B" in k)
    original=AutoModelForCausalLM.from_pretrained(base,local_files_only=True).eval()
    ids=torch.tensor([[3,5,6,5,4]])
    with torch.no_grad():
        before=original(ids).logits.clone()
        restored=PeftModel.from_pretrained(original,out,local_files_only=True).eval()
        after=restored(ids).logits
    assert not torch.equal(before,after)
    assert not report["qualified"]

def test_real_full_sft_roundtrip(tmp_path,local_model):
    torch=pytest.importorskip("torch")
    from transformers import AutoModelForCausalLM
    base,data,manifest,digest=local_model
    out=tmp_path/"candidate"
    report=train(base,data,out,expected_sha256=digest,steps=2,allow_training=True)
    assert all(math.isfinite(x) for x in report["losses"])
    assert inventory(base)==manifest
    old=AutoModelForCausalLM.from_pretrained(base,local_files_only=True).eval()
    new=AutoModelForCausalLM.from_pretrained(out,local_files_only=True).eval()
    ids=torch.tensor([[3,5,6,5,4]])
    with torch.no_grad():
        assert not torch.equal(old(ids).logits,new(ids).logits)
    assert not report["qualified"]

def test_manifest_rejects_missing_file(tmp_path,local_model):
    base,data,manifest,digest=local_model
    manifest.pop(next(iter(manifest)))
    with pytest.raises(ValueError,match="incomplete"):
        train_adapter(base,data,tmp_path/"rejected",base_manifest=manifest,corpus_sha256=digest,
            targets=["c_attn"],steps=2,allow_training=True)
    assert not (tmp_path/"rejected").exists()
