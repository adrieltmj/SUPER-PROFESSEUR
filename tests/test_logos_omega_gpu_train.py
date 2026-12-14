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


def test_v3_archive_commitments_match_preserved_evidence():
    from pathlib import Path
    from super_professeur import logos_omega_gpu_verify_v3 as recovery
    from super_professeur.logos_v3_provider import ADAPTER_SHA, MANIFEST_SHA
    evidence=json.loads((Path(__file__).resolve().parents[1]/"docs/evidence/logos-v3-recovery.json").read_text())["recovery"]["evidence"]
    assert recovery.ARCHIVE_SHA256=={
        "output/report.json":evidence["report_sha256"],
        "output/training.json":evidence["training_sha256"],
        "output/predictions.jsonl":evidence["predictions_sha256"],
        "anchored-preflight.json":evidence["preflight_sha256"]}
    assert recovery.CHECKPOINT_SHA256==evidence["checkpoint_manifest_sha256"]
    assert len(recovery.CHECKPOINT_SHA256)==13
    assert recovery.CHECKPOINT_SHA256["adapter-step-144"]==MANIFEST_SHA
    assert recovery.ADAPTER_SHA==evidence["adapter_parameter_sha256"]==ADAPTER_SHA


def test_v3_archive_rejects_tampered_reports_and_checkpoints(tmp_path,monkeypatch):
    import hashlib
    from super_professeur import logos_omega_gpu_verify_v3 as recovery
    from super_professeur.logos_omega_gpu_diagnostic import MODEL
    root=tmp_path/"archive"
    checkpoint=root/"output"/"adapter-step-144"
    checkpoint.mkdir(parents=True)
    reports={}
    for name in recovery.ARCHIVE_SHA256:
        path=root/name
        path.write_text("fixture "+name)
        reports[name]=hashlib.sha256(path.read_bytes()).hexdigest()
    config=checkpoint/"adapter_config.json"
    config.write_text(json.dumps({"base_model_name_or_path":MODEL,"peft_type":"LORA","r":8,"target_modules":["q_proj","v_proj"]}))
    weights=checkpoint/"adapter_model.safetensors"
    weights.write_bytes(b"fixture weights")
    manifest=checkpoint/"manifest.json"
    manifest.write_text(json.dumps({p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in (config,weights)}))
    monkeypatch.setattr(recovery,"ARCHIVE_SHA256",reports)
    monkeypatch.setattr(recovery,"CHECKPOINT_SHA256",{checkpoint.name:hashlib.sha256(manifest.read_bytes()).hexdigest()})
    assert recovery.verify_archive_identity(root) is True
    report=root/"output/report.json"
    original=report.read_bytes()
    report.write_bytes(b"changed report")
    with pytest.raises(ValueError,match="Pinned V3 archive mismatch"):
        recovery.verify_archive_identity(root)
    report.write_bytes(original)
    weights.write_bytes(b"different weights")
    with pytest.raises(ValueError,match="Adapter hash mismatch"):
        recovery.verify_archive_identity(root)
    manifest.write_text(json.dumps({p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in (config,weights)}))
    with pytest.raises(ValueError,match="Adapter manifest commitment mismatch"):
        recovery.verify_archive_identity(root)


def test_v3_backup_roundtrip_and_tamper_rejection(tmp_path,monkeypatch):
    import hashlib
    import zipfile
    from super_professeur import logos_omega_gpu_verify_v3 as recovery
    from super_professeur.logos_omega_gpu_diagnostic import MODEL
    root=tmp_path/"source"
    first=tmp_path/"original"
    checkpoint=root/"output"/"adapter-step-144"
    checkpoint.mkdir(parents=True)
    (first/"recovery").mkdir(parents=True)
    (root/"exit_code").write_text("0")
    (first/"recovery/diagnostic-report.json").write_text("diagnostic")
    (first/"recovery/predictions.jsonl").write_text("predictions")
    reports={}
    for name in recovery.ARCHIVE_SHA256:
        p=root/name
        p.write_text("fixture "+name)
        reports[name]=recovery.sha(p)
    config=checkpoint/"adapter_config.json"
    config.write_text(json.dumps({"base_model_name_or_path":MODEL,"peft_type":"LORA","r":8,"target_modules":["q_proj","v_proj"]}))
    weights=checkpoint/"adapter_model.safetensors"
    weights.write_bytes(b"fixture weights")
    manifest=checkpoint/"manifest.json"
    manifest.write_text(json.dumps({p.name:recovery.sha(p) for p in (config,weights)}))
    monkeypatch.setattr(recovery,"ARCHIVE_SHA256",reports)
    monkeypatch.setattr(recovery,"CHECKPOINT_SHA256",{checkpoint.name:recovery.sha(manifest)})
    # Exercise the real identity and ZIP checks, not GPU inference or real 7B weights.
    def fixture_verify(v3,original):
        assert recovery.verify_archive_identity(v3)
        assert (v3/"exit_code").read_text()=="0"
        assert (original/"recovery/diagnostic-report.json").read_text()=="diagnostic"
        assert (original/"recovery/predictions.jsonl").read_text()=="predictions"
        return {"fixture":True}
    monkeypatch.setattr(recovery,"verify_files",fixture_verify)
    out=tmp_path/"backup.zip"
    result=recovery.export_backup(root,first,out)
    assert result==recovery.verify_backup(out)
    assert result["archive_sha256"]==hashlib.sha256(out.read_bytes()).hexdigest()
    assert result["file_verification_passed"] and not result["external_storage_verified"]
    assert not result["base_weights_included"] and not result["gpu_restoration_performed"]
    assert not result["training_performed"]
    with pytest.raises(FileExistsError):recovery.export_backup(root,first,out)
    assert not out.with_name(out.name+".partial").exists()
    with zipfile.ZipFile(out) as z:
        members={n:z.read(n) for n in z.namelist()}
    bad=tmp_path/"bad.zip"
    with zipfile.ZipFile(bad,"w") as z:
        for name,data in members.items():z.writestr(name,data)
        z.writestr("../outside",b"bad")
    with pytest.raises(ValueError,match="Unexpected backup member"):
        recovery.verify_backup(bad)
    assert not (tmp_path/"outside").exists()
    with zipfile.ZipFile(bad,"w") as z:
        for name,data in members.items():
            z.writestr(name,b"altered" if name=="v3/output/report.json" else data)
    with pytest.raises(ValueError,match="Pinned V3 archive mismatch"):
        recovery.verify_backup(bad)
