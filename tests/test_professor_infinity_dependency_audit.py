import base64
import hashlib
from types import SimpleNamespace
import pytest
from super_professeur import professor_infinity_dependency_audit as audit

def digest(raw):
    return base64.urlsafe_b64encode(hashlib.sha256(raw).digest()).decode().rstrip("=")

def entry(name,raw=b"expected",mode="sha256"):
    return SimpleNamespace(name=name,hash=SimpleNamespace(mode=mode,value=digest(raw)))

class Distribution:
    def __init__(self,root,files):
        self.root=root
        self.files=files
    def locate_file(self,item):
        return self.root/(item if isinstance(item,str) else item.name)

def install_fake(monkeypatch,tmp_path,files):
    root=tmp_path/"site"
    root.mkdir()
    monkeypatch.setattr(audit.metadata,"distribution",lambda name:Distribution(root,files))
    return root

def test_inventory_sorted_and_stable(monkeypatch):
    rows=[SimpleNamespace(metadata={"Name":"Zeta_Pkg"},version="1.0"),
          SimpleNamespace(metadata={"Name":"Alpha"},version="2.0")]
    monkeypatch.setattr(audit.metadata,"distributions",lambda:iter(rows))
    first=audit.inventory()
    rows.reverse()
    assert audit.inventory()["inventory_sha256"]==first["inventory_sha256"]
    assert [x["name"] for x in first["packages"]]==["alpha","zeta-pkg"]
    assert not first["reproducible_lock"] and not first["vulnerability_scan_performed"]

def test_duplicate_distribution(monkeypatch):
    rows=[SimpleNamespace(metadata={"Name":name},version="1") for name in ("a_b","A-B")]
    monkeypatch.setattr(audit.metadata,"distributions",lambda:iter(rows))
    with pytest.raises(ValueError):
        audit.inventory()

@pytest.mark.parametrize("name",["","../x","x/y",None,"a"*129])
def test_invalid_names(name):
    with pytest.raises(ValueError):
        audit.canonical(name)

def test_record_match(monkeypatch,tmp_path):
    root=install_fake(monkeypatch,tmp_path,[entry("module.py")])
    (root/"module.py").write_bytes(b"expected")
    r=audit.verify_distribution("pkg")
    assert r["status"]=="matched_record" and r["counts"]["verified"]==1
    assert not r["publisher_authenticated"]

def test_corrupt_and_missing_files(monkeypatch,tmp_path):
    root=install_fake(monkeypatch,tmp_path,[entry("bad.py"),entry("missing.py")])
    (root/"bad.py").write_bytes(b"modified")
    r=audit.verify_distribution("pkg")
    assert r["status"]=="failed"
    assert r["counts"]["mismatch"]==r["counts"]["missing"]==1

def test_scope_and_limits(monkeypatch,tmp_path):
    files=[entry("../outside"),entry("large"),entry("legacy",mode="md5"),
           SimpleNamespace(name="record",hash=None)]
    root=install_fake(monkeypatch,tmp_path,files)
    (tmp_path/"outside").write_bytes(b"private")
    (root/"large").write_bytes(b"12345")
    monkeypatch.setattr(audit,"MAX_FILE_BYTES",4)
    r=audit.verify_distribution("pkg")
    assert r["status"]=="partial" and r["checked_bytes"]==0
    for k in ("outside_root","limit","unsupported","unhashed"):
        assert r["counts"][k]==1

def test_missing_record(monkeypatch,tmp_path):
    install_fake(monkeypatch,tmp_path,None)
    assert audit.verify_distribution("pkg")["status"]=="no_record"

def test_cli_partial_fails(monkeypatch,capsys):
    monkeypatch.setattr(audit,"inventory",lambda:{"packages":[]})
    monkeypatch.setattr(audit,"verify_distribution",lambda name:{"name":name,"status":"partial"})
    assert audit.main(["--verify","fastapi"])==1
    assert '"partial"' in capsys.readouterr().out

def test_cli_inventory_only(monkeypatch,capsys):
    monkeypatch.setattr(audit,"inventory",lambda:{"packages":[]})
    assert audit.main([])==0
    assert "packages" in capsys.readouterr().out
