import json
import pytest
from super_professeur.logos_omega_gpu_train import authorize,save_adapter,write_json

def test_authorization_cannot_be_inferred_from_failed_gate():
    h="a"*64
    review={"requires_owner_review":True}
    with pytest.raises(ValueError):authorize(review,h,h,True,False)
    with pytest.raises(ValueError):authorize(review,h,"b"*64,True,True)
    with pytest.raises(ValueError):authorize(review,h,h,False,True)
    authorize(review,h,h,True,True)

def test_adapter_checkpoint_manifest_and_no_overwrite(tmp_path):
    class Model:
        def save_pretrained(self,path,safe_serialization):
            assert safe_serialization
            (path/"adapter_config.json").write_text("{}")
            (path/"adapter_model.safetensors").write_bytes(b"fixture")
    p,files=save_adapter(Model(),tmp_path,1)
    assert p.name=="adapter-step-001"
    assert json.loads((p/"manifest.json").read_text())==files
    with pytest.raises(FileExistsError):save_adapter(Model(),tmp_path,1)

def test_partial_checkpoint_never_looks_final(tmp_path):
    class Model:
        def save_pretrained(self,path,safe_serialization):
            (path/"adapter_config.json").write_text("{}")
    with pytest.raises(RuntimeError):save_adapter(Model(),tmp_path,1)
    assert not (tmp_path/"adapter-step-001").exists()

@pytest.mark.parametrize("kl_weight",[0.0,1.0])
def test_real_qwen_pilot_loop(tmp_path,kl_weight):
    torch=pytest.importorskip("torch")
    pytest.importorskip("peft")
    from transformers import Qwen2Config,Qwen2ForCausalLM
    from peft import LoraConfig,TaskType,get_peft_model,PeftModel
    from peft.utils import get_peft_model_state_dict
    from super_professeur.logos_omega_gpu_train import train_steps
    from super_professeur.logos_omega_neural import parameter_digest
    torch.set_num_threads(1)
    torch.manual_seed(123)
    model=Qwen2ForCausalLM(Qwen2Config(vocab_size=32,hidden_size=32,
         intermediate_size=64,num_hidden_layers=1,num_attention_heads=4,
         num_key_value_heads=2,max_position_embeddings=64))
    model=get_peft_model(model,LoraConfig(task_type=TaskType.CAUSAL_LM,r=8,lora_alpha=16,
         lora_dropout=0.0,bias="none",target_modules=["q_proj","v_proj"]))
    class Tokenizer:
        eos_token_id=2
        def apply_chat_template(self,*args,**kwargs):return [1,3,4]
        def encode(self,*args,**kwargs):return [6,7]
    frozen={n:p for n,p in model.named_parameters() if not p.requires_grad}
    base_before=parameter_digest(frozen)
    adapter_before=parameter_digest(get_peft_model_state_dict(model))
    losses,path,files=train_steps(model,Tokenizer(),[{"prompt":"q","chosen":"a"}]*2,
         tmp_path,tmp_path/"progress.jsonl",device="cpu",learning_rate=2e-5,kl_weight=kl_weight)
    assert len(losses)==2
    assert parameter_digest(frozen)==base_before
    trained=parameter_digest(get_peft_model_state_dict(model))
    assert trained!=adapter_before
    assert "adapter_model.safetensors" in files
    model.gradient_checkpointing_disable()
    model.disable_input_require_grads()
    restored=PeftModel.from_pretrained(model.unload(),path,is_trainable=False,local_files_only=True).eval()
    assert parameter_digest(get_peft_model_state_dict(restored))==trained
