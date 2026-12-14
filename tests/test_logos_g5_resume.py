import pytest
from types import SimpleNamespace
from super_professeur import logos_g5_resume as r
from super_professeur.logos_omega_foundation import digest

class Tokenizer:
    eos_token_id=2
    def apply_chat_template(self,*args,**kwargs):
        return [1,3,4]
    def encode(self,*args,**kwargs):
        return [6,7]

@pytest.fixture(scope="module")
def fixed_plan():
    from super_professeur.logos_g5_adaptation_plan import plan
    return plan()

@pytest.fixture
def use_plan(monkeypatch,fixed_plan):
    monkeypatch.setattr(r,"plan",lambda:fixed_plan)

@pytest.mark.parametrize("cycle",[1,2])
def test_preflight_fixed_cycles(cycle,use_plan):
    p=r.preflight(cycle,Tokenizer())
    assert p["steps"]==108 and p["input_tokens"]==648
    assert p["supervised_tokens"]==324
    assert p["max_sequence_tokens"]==6
    assert len(p["tokenized_examples"])==108
    assert p["preflight_sha256"]==digest({k:v for k,v in p.items() if k!="preflight_sha256"})
    assert not p["ready_to_train"] and not p["training_performed"]

def test_preflight_rejects_bad_cycle():
    for cycle in (0,3,True,"1"):
        with pytest.raises(ValueError,match="Only two"):
            r.preflight(cycle,Tokenizer())

def test_preflight_rejects_changed_curriculum(monkeypatch,fixed_plan):
    import copy
    p=copy.deepcopy(fixed_plan)
    p["cycles"][0]["rows"][0]["chosen"]="not a trusted answer"
    monkeypatch.setattr(r,"plan",lambda:p)
    with pytest.raises(ValueError,match="commitment mismatch"):
        r.preflight(1,Tokenizer())

def test_preflight_rejects_invalid_supervision(monkeypatch,use_plan):
    monkeypatch.setattr(r,"encode",lambda *args:([1,2,3],[-100,9,2]))
    with pytest.raises(ValueError,match="supervision mask"):
        r.preflight(1,Tokenizer())

def test_preflight_rejects_cumulative_budget(monkeypatch,use_plan):
    monkeypatch.setattr(r,"encode",lambda *args:([1]*399+[2],[-100]*399+[2]))
    with pytest.raises(ValueError,match="token budget"):
        r.preflight(1,Tokenizer())

def test_restore_confirmation_before_loading():
    with pytest.raises(ValueError,match="confirmation"):
        r.load_v3_parent(None,None)
    with pytest.raises(ValueError,match="unadapted"):
        r.load_v3_parent(SimpleNamespace(config=SimpleNamespace(model_type="wrong")),None,confirm_restore=True)

def test_disk_parent_inventory_and_digest(monkeypatch,tmp_path):
    files={"adapter_config.json":"fixture","adapter_model.safetensors":"fixture"}
    for name in list(files)+["manifest.json"]:
        (tmp_path/name).write_bytes(b"fixture")
    monkeypatch.setattr(r,"adapter_manifest",lambda *args:files)
    monkeypatch.setattr(r,"tensor_digest",lambda *args:{"tensors":112,"parameters":2523136,
                         "serialized_parameter_sha256":r.ADAPTER_SHA})
    assert r.inspect_v3_parent(tmp_path)["adapter_sha256"]==r.ADAPTER_SHA
    (tmp_path/"extra.bin").write_bytes(b"extra")
    with pytest.raises(ValueError,match="contents"):
        r.inspect_v3_parent(tmp_path)
    (tmp_path/"extra.bin").unlink()
    monkeypatch.setattr(r,"tensor_digest",lambda *args:{"tensors":112,"parameters":2523136,
                         "serialized_parameter_sha256":"wrong"})
    with pytest.raises(ValueError,match="tensor identity"):
        r.inspect_v3_parent(tmp_path)

def test_loaded_parameter_guards(monkeypatch):
    class Parameter:
        def __init__(self,n,trainable):
            self.n=n
            self.requires_grad=trainable
        def numel(self):
            return self.n
    base=Parameter(100,False)
    adapter=Parameter(8,True)
    model=SimpleNamespace(named_parameters=lambda:[("base.weight",base),("lora_A.weight",adapter)])
    state=lambda model:{"lora_A.weight":adapter}
    monkeypatch.setattr(r,"parameter_digest",lambda params:"a" if "lora_A.weight" in params else "b")
    args=dict(base_sha="b",adapter_sha="a",expected_parameters=8,expected_tensors=1,trainable=True)
    assert r._verify_loaded(model,state,**args)["trainable_parameters"]==8
    base.requires_grad=True
    with pytest.raises(ValueError,match="base"):
        r._verify_loaded(model,state,**args)
    base.requires_grad=False
    adapter.requires_grad=False
    with pytest.raises(ValueError,match="trainable"):
        r._verify_loaded(model,state,**args)
    adapter.requires_grad=True
    with pytest.raises(ValueError,match="commitment"):
        r._verify_loaded(model,state,**{**args,"adapter_sha":"wrong"})

def test_real_tiny_peft_restoration(tmp_path):
    torch=pytest.importorskip("torch")
    pytest.importorskip("peft")
    from transformers import Qwen2Config,Qwen2ForCausalLM
    from peft import LoraConfig,TaskType,get_peft_model,PeftModel
    from peft.utils import get_peft_model_state_dict
    torch.manual_seed(17)
    base=Qwen2ForCausalLM(Qwen2Config(vocab_size=32,hidden_size=32,intermediate_size=64,
             num_hidden_layers=1,num_attention_heads=4,num_key_value_heads=2,max_position_embeddings=64))
    model=get_peft_model(base,LoraConfig(task_type=TaskType.CAUSAL_LM,r=8,lora_alpha=16,
                      lora_dropout=0.0,bias="none",target_modules=["q_proj","v_proj"]))
    state=get_peft_model_state_dict(model)
    base_sha=r.parameter_digest({k:v for k,v in model.named_parameters() if "lora_" not in k})
    # Make a nontrivial checkpoint, without an optimizer or paid compute.
    with torch.no_grad():
        for n,p in model.named_parameters():
            if "lora_B" in n:
                p.fill_(0.01)
    state=get_peft_model_state_dict(model)
    adapter_sha=r.parameter_digest(state)
    count=sum(v.numel() for v in state.values()); tensors=len(state)
    model.save_pretrained(tmp_path,safe_serialization=True)
    restored=PeftModel.from_pretrained(model.unload(),tmp_path,is_trainable=True,local_files_only=True)
    evidence=r._verify_loaded(restored,get_peft_model_state_dict,base_sha=base_sha,adapter_sha=adapter_sha,
                              expected_parameters=count,expected_tensors=tensors,trainable=True)
    assert evidence["trainable_parameters"]==count
