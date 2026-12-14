import base64
import hashlib
import time
import pytest
from super_professeur import runpod_private_backup_transfer as t


@pytest.fixture
def archive(monkeypatch,tmp_path):
    data = b"private-backup-test"*50
    monkeypatch.setattr(t,"SIZE",len(data))
    monkeypatch.setattr(t,"SHA",hashlib.sha256(data).hexdigest())
    monkeypatch.setattr(t,"CHUNK",128)
    folder = tmp_path/"private"
    return data,folder


def reader(data):
    def read(command):
        if len(command)==4:
            return f"{len(data)} {hashlib.sha256(data).hexdigest()}"
        start,n = map(int,command[-2:])
        return base64.b64encode(data[start:start+n]).decode()
    return read


def test_transfer_and_no_overwrite(archive):
    data,folder=archive
    final,part,offset=t.prepare(folder)
    assert t.transfer(reader(data),final,part,offset,time.monotonic()+120)==final
    assert final.read_bytes()==data and not part.exists()
    assert t.prepare(folder)[2]==len(data)


def test_resume(archive):
    data,folder=archive
    final,part,_=t.prepare(folder)
    part.write_bytes(data[:128])
    final,part,offset=t.prepare(folder)
    assert offset==128
    t.transfer(reader(data),final,part,offset,time.monotonic()+120)
    assert t.verify_file(final)


def test_wrong_remote(archive):
    data,folder=archive
    final,part,offset=t.prepare(folder)
    with pytest.raises(ValueError,match="identity"):
        t.transfer(reader(b"wrong"),final,part,offset,time.monotonic()+120)
    assert not final.exists()


def test_deadline_preserves_partial(archive):
    data,folder=archive
    final,part,_=t.prepare(folder)
    part.write_bytes(data[:128])
    with pytest.raises(RuntimeError,match="Lease"):
        t.transfer(reader(data),final,part,128,time.monotonic())
    assert part.read_bytes()==data[:128] and not final.exists()


def test_bad_local_prefix_never_published(archive):
    data,folder=archive
    final,part,_=t.prepare(folder)
    part.write_bytes(b"x"*128)
    with pytest.raises(ValueError,match="SHA-256"):
        t.transfer(reader(data),final,part,128,time.monotonic()+120)
    assert not final.exists() and part.exists()


def test_existing_bad_final_refused(archive):
    _,folder=archive
    final,_,_=t.prepare(folder)
    final.write_bytes(b"bad")
    with pytest.raises(ValueError,match="Existing"):
        t.prepare(folder)


def test_public_directory_refused(archive):
    _,folder=archive
    folder.mkdir(mode=0o755)
    with pytest.raises(ValueError,match="private"):
        t.prepare(folder)


def test_partial_symlink_refused(archive):
    _,folder=archive
    _,part,_=t.prepare(folder)
    part.symlink_to(folder/"other")
    with pytest.raises(ValueError,match="partial"):
        t.prepare(folder)
