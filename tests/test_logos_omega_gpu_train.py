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
