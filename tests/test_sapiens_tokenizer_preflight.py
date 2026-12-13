from hashlib import sha1,sha256
import pytest
from super_professeur.sapiens_tokenizer_preflight import verify_blob,prompt_ids,FILES,MAX_TOTAL

def test_git_and_lfs_integrity():
    raw=b"sample bytes";size=len(raw)
    git=sha1(b"blob "+str(size).encode()+b"\0"+raw).hexdigest()
    digest=sha256(raw).hexdigest()
    assert verify_blob(raw,size=size,blob_id=git)["sha256"]==digest
    assert verify_blob(raw,size=size,blob_id=None,lfs_sha256=digest)["publisher_object_verified"]
    with pytest.raises(ValueError,match="Git blob"):verify_blob(raw,size=size,blob_id="0"*40)
    with pytest.raises(ValueError,match="LFS"):verify_blob(raw,size=size,blob_id=git,lfs_sha256="0"*64)
    with pytest.raises(ValueError,match="size"):verify_blob(raw,size=size+1,blob_id=git)

def test_prompt_budget_and_allowlist():
    class Tokenizer:
        def apply_chat_template(self,*args,**kwargs):return [1]*1280
    assert len(prompt_ids(Tokenizer(),"example"))==1280
    class TooLong:
        def apply_chat_template(self,*args,**kwargs):return [1]*1281
    with pytest.raises(ValueError,match="context"):prompt_ids(TooLong(),"example")
    assert len(FILES)==6 and MAX_TOTAL==20*1024*1024
    assert all(not n.endswith((".safetensors",".bin",".py")) for n in FILES)

def test_dependencies_checked_before_download(monkeypatch):
    from super_professeur import sapiens_tokenizer_preflight as p
    def installed(name):
        if name=="jinja2":raise p.metadata.PackageNotFoundError(name)
        return p.PINS[name]
    monkeypatch.setattr(p.metadata,"version",installed)
    monkeypatch.setattr(p,"source_files",lambda path:pytest.fail("Unexpected download before dependency check"))
    with pytest.raises(RuntimeError,match="Missing tokenizer dependency: jinja2"):p.run()
    monkeypatch.setattr(p.metadata,"version",lambda n:"0.0" if n=="jinja2" else p.PINS[n])
    with pytest.raises(RuntimeError,match="version mismatch: jinja2"):p.check_dependencies()
    monkeypatch.setattr(p.metadata,"version",lambda n:p.PINS[n])
    assert p.check_dependencies()["jinja2"]=="3.1.6"
