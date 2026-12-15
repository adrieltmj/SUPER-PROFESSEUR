import pytest
from super_professeur.sapiens_gpu_training import configuration,save_checkpoint,verify_checkpoint

class FakeAdapter:
    def save_pretrained(self,path,safe_serialization):
        assert safe_serialization
        (path/"adapter_model.safetensors").write_bytes(b"test")
        (path/"adapter_config.json").write_text("{}")

def test_config():
    c=configuration("smol135","lora",2,1)
    assert len(c["revision"])==40
    assert c["optimizer"]=="sgd_no_momentum"
    for args in [("unknown","lora",1,1),("smol135","bad",1,1),("smol135","lora",4,1),("smol135","qlora",1,8)]:
        with pytest.raises(ValueError):
            configuration(*args)

def test_checkpoint(tmp_path):
    c=configuration("smol135","lora",2,1)
    env={"gpu":"fake"}
    path=save_checkpoint(tmp_path,1,FakeAdapter(),c,"data",[0.5],env)
    assert verify_checkpoint(path,c,"data",env)["epoch"]==1
    with pytest.raises(ValueError):
        verify_checkpoint(path,c,"different",env)
    with pytest.raises(FileExistsError):
        save_checkpoint(tmp_path,1,FakeAdapter(),c,"data",[],env)
    (path/"adapter_model.safetensors").write_bytes(b"changed")
    with pytest.raises(ValueError):
        verify_checkpoint(path,c,"data",env)
