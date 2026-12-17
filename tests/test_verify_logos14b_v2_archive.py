import hashlib
import io
import json
import sys
import tarfile
from pathlib import Path
import pytest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
from verify_logos14b_v2_archive import verify, PREFIX

def make(tmp, fault=None):
    weights=b'fixture, not actual model'; manifest=b'{}'
    h=hashlib.sha256(weights).hexdigest(); m=hashlib.sha256(manifest).hexdigest()
    cp={'steps':240,'adapter_sha256':h}
    rows={PREFIX+'adapter_model.safetensors':weights,PREFIX+'adapter_config.json':json.dumps({'peft_type':'LORA','r':4,'lora_alpha':8,'target_modules':['q_proj','v_proj'],'layers_to_transform':list(range(32,40))}).encode(),PREFIX+'checkpoint.json':json.dumps(cp).encode(),'v2-archive/report.json':json.dumps({'status':'complete','steps':240,'manifest_sha256':m,'checkpoint':cp}).encode(),'reference.json':json.dumps({'origin':'https://huggingface.co/Qwen/Qwen3-14B','revision':'40c069824f4251a91eefaf281ebe4c544efd3e18','parameters':14768307200}).encode(),'manifest.json':manifest}
    if fault=='weights': rows[PREFIX+'adapter_model.safetensors']=b'wrong'
    if fault=='manifest': rows['manifest.json']=b'wrong'
    if fault=='missing': del rows['reference.json']
    if fault=='report': rows['v2-archive/report.json']=b'{}'
    if fault=='traversal': rows['../outside']=b'bad'
    if fault=='config': rows[PREFIX+'adapter_config.json']=b'{}'
    p=tmp/'test.tar.gz'
    with tarfile.open(p,'w:gz') as t:
        for name,data in rows.items():
            info=tarfile.TarInfo(name); info.size=len(data); t.addfile(info,io.BytesIO(data))
        if fault=='link':
            info=tarfile.TarInfo('link'); info.type=tarfile.SYMTYPE; info.linkname='/etc/passwd'; t.addfile(info)
    return p,h,m

def test_valid_fixture(tmp_path):
    p,h,m=make(tmp_path)
    assert verify(p,h,m)['verified'] is True
    with pytest.raises(ValueError): verify(p)

@pytest.mark.parametrize('fault',['weights','manifest','missing','report','traversal','config','link'])
def test_reject(tmp_path,fault):
    p,h,m=make(tmp_path,fault)
    with pytest.raises(ValueError): verify(p,h,m)
