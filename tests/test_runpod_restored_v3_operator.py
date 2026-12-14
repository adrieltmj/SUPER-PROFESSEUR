import io
import tarfile
import pytest
from super_professeur import runpod_restored_v3_operator as r


def test_pack_private_adapter_separate_from_source():
    files={"manifest.json":b"manifest","adapter_config.json":b"config","adapter_model.safetensors":b"weights"}
    with tarfile.open(fileobj=io.BytesIO(r.pack(b"source",files))) as z:
        assert set(z.getnames())=={"source.tar.gz",*("adapter/"+n for n in files)}
        for name,data in files.items():
            assert z.extractfile("adapter/"+name).read()==data


def test_pack_rejects_unexpected_member():
    with pytest.raises(ValueError,match="Unexpected"):
        r.pack(b"source",{"../bad":b"data"})


def test_pack_size_guard(monkeypatch):
    monkeypatch.setattr(r,"MAX_BUNDLE",1)
    with pytest.raises(ValueError,match="limit"):
        r.pack(b"source",{})


def test_restored_identity_must_match(tmp_path,monkeypatch):
    monkeypatch.setattr(r,"inspect",lambda root:{"serialized_matches_pinned_runtime_digest":False})
    with pytest.raises(ValueError,match="identity"):
        r.restored_files(tmp_path)


def test_local_preflight_never_starts(monkeypatch,tmp_path,capsys):
    import sys
    monkeypatch.setattr(sys,"argv",["restore","--commit","a"*40,"--report",str(tmp_path/"report.xml")])
    monkeypatch.setattr(r,"bundle",lambda *args:b"private")
    monkeypatch.setattr(r,"api",lambda *args:pytest.fail("unexpected API"))
    monkeypatch.setattr(r,"execute",lambda *args,**kwargs:pytest.fail("unexpected start"))
    r.main()
    assert "LOCAL PREFLIGHT PASS" in capsys.readouterr().out
