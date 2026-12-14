import pytest
from super_professeur import runpod_fresh_restore_operator as r


def fixture():
    name=r.PREFIX+"a"*32
    end=r.deadline(30)
    body=r.payload(name,end)
    pod={**body,"id":"newpod123","status":"RUNNING","cost":0.59,"locked":False}
    return name,end,body,pod


def test_create_request_native_lease_and_no_queue():
    name,end,body,pod=fixture()
    assert body["stopAt"]==end and "queue" not in body
    assert body["mounts"]=={} and body["ports"]==[]
    r.verify_created(pod,name,end)


@pytest.mark.parametrize("key,value",[
    ("stopAt",None),("cost",0.69),("mounts",{"persistent":{"size":50}}),
    ("ports",["8888/http"]),("id",r.POD),("locked",True),
    ("gpu",{"id":"NVIDIA A40","count":0})])
def test_rejects_unsafe_allocation(key,value):
    name,end,_,pod=fixture()
    pod[key]=value
    with pytest.raises(ValueError):
        r.verify_created(pod,name,end)


def test_inference_result_cannot_be_skipped():
    name="test_real_v3_teaching_service_opt_in"
    r.validate_xml(f'<testsuites><testsuite><testcase name="{name}"/></testsuite></testsuites>')
    with pytest.raises(ValueError):
        r.validate_xml(f'<testsuites><testsuite><testcase name="{name}"><skipped/></testcase></testsuite></testsuites>')


def test_local_only(monkeypatch,tmp_path,capsys):
    import sys
    monkeypatch.setattr(sys,"argv",["fresh","--commit","a"*40,"--report",str(tmp_path/"result.xml")])
    monkeypatch.setattr(r,"bundle",lambda *args:b"private")
    monkeypatch.setattr(r,"create",lambda *args:pytest.fail("Unexpected allocation"))
    r.main()
    assert "LOCAL PREFLIGHT PASS" in capsys.readouterr().out
