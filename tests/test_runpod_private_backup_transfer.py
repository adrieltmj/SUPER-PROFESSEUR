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



def test_provider_error_explains_rejection_without_key(monkeypatch):
    import io
    from urllib.error import HTTPError
    monkeypatch.setenv("RUNPOD_API_KEY","private-test-secret")
    err=HTTPError("https://api.runpod.io",400,"Bad Request",None,
                  io.BytesIO(b'{"message":"GPU unavailable private-test-secret"}'))
    message=t.provider_error(err)
    assert "HTTP 400" in message and "GPU unavailable" in message
    assert "private-test-secret" not in message
    assert "no automatic restart" in message


def test_provider_error_non_json():
    import io
    from urllib.error import HTTPError
    err=HTTPError("https://api.runpod.io",400,"Bad Request",None,io.BytesIO(b"not json"))
    assert "No readable provider detail" in t.provider_error(err)



def cpu_pod():
    return {"id":t.POD,"name":t.NAME,"status":"EXITED","locked":False,
            "mounts":{"persistent":{"path":"/workspace","size":100}},
            "gpu":{"id":"NVIDIA A40","count":0},"cost":0.295}


def test_cpu_policy_accepts_retained_zero_gpu():
    t.cpu_policy(cpu_pod(),30)


@pytest.mark.parametrize("key,value",[
    ("cost",0.59),("cost","NaN"),("cost",None),
    ("gpu",{"id":"NVIDIA A40","count":1}),
    ("gpu",{"id":"NVIDIA A40","count":False}),
    ("mounts",{"persistent":{"path":"/workspace","size":99}}),
    ("id","different"),("locked",True),("status","RUNNING")])
def test_cpu_policy_refuses_changed_allocation(key,value):
    p=cpu_pod()
    p[key]=value
    with pytest.raises(ValueError):
        t.cpu_policy(p,30)


def test_cpu_policy_checks_running_mode():
    p=cpu_pod()
    p["status"]="RUNNING"
    t.cpu_policy(p,30,running=True)
    p["gpu"]["count"]=1
    with pytest.raises(ValueError):
        t.cpu_policy(p,30,running=True)



def test_android_local_finalization_without_hardlink(archive,monkeypatch):
    data,folder=archive
    final,part,_=t.prepare(folder)
    part.write_bytes(data)
    monkeypatch.delattr(t.os,"link",raising=False)
    assert t.finalize_local(final,part)==final
    assert t.verify_file(final) and not part.exists()


def test_complete_partial_execute_never_calls_api(archive,monkeypatch):
    data,folder=archive
    final,part,_=t.prepare(folder)
    part.write_bytes(data)
    monkeypatch.setattr(t,"api",lambda *a: pytest.fail("Unexpected API call"))
    assert t.execute(folder,cpu_only=True)==final


def test_android_existing_invalid_final_not_overwritten(archive,monkeypatch):
    data,folder=archive
    final,part,_=t.prepare(folder)
    part.write_bytes(data)
    final.write_bytes(b"existing")
    monkeypatch.delattr(t.os,"link",raising=False)
    with pytest.raises(FileExistsError):
        t.finalize_local(final,part)
    assert final.read_bytes()==b"existing" and part.read_bytes()==data
