import json
from types import SimpleNamespace
import pytest
from fastapi.testclient import TestClient
from super_professeur import professor_infinity_platform as p
from super_professeur.professor_infinity_resources import Hardware, MIB

@pytest.mark.parametrize("system", ["Android", "Windows", "Linux", "Darwin", "Unknown"])
def test_platform_targets(monkeypatch,system):
    monkeypatch.setattr(p.resources,"probe",lambda:Hardware(
        system,"arm64",4,4,4096*MIB,2048*MIB,"not_detected"))
    r=p.preflight()
    assert r["platform_targeted"] == (system!="Unknown")
    assert r["ready_to_try"] == (system!="Unknown")
    assert not r["physical_device_validated"]
    assert not r["native_package_validated"]

def test_missing_dependency(monkeypatch):
    monkeypatch.setattr(p.resources,"probe",lambda:Hardware(
        "Linux","x86_64",4,4,4096*MIB,2048*MIB,"not_detected"))
    def missing(name,*args):
        if name=="uvicorn":
            raise ImportError(name)
        return object()
    monkeypatch.setattr(p,"import_module",missing)
    r=p.preflight()
    assert r["missing_dependencies"]==["uvicorn"]
    assert not r["ready_to_try"]

def test_offline_atelier_real_smoke():
    c=TestClient(p.make_app(),base_url="http://127.0.0.1:8000")
    assert c.get("/workspace").status_code==200
    assert c.get("/workspace/offline/status").json()["offline_mode"]
    assert c.post("/workspace/calculate",json={"left":"1","operation":"add","right":"2"}).json()["value"]=="3"

def test_check_does_not_start_server(monkeypatch,capsys):
    monkeypatch.setattr(p,"preflight",lambda:{"ready_to_try":True})
    monkeypatch.setattr(p,"make_app",lambda **kw:object())
    monkeypatch.setattr(p,"import_module",lambda *args:pytest.fail("Unexpected server start"))
    assert p.main([])==0
    result=json.loads(capsys.readouterr().out)
    assert result["offline_mode"] and result["app_constructed"]

def test_launcher_loopback_only(monkeypatch,capsys):
    app=object()
    calls=[]
    monkeypatch.setattr(p,"preflight",lambda:{"ready_to_try":True})
    monkeypatch.setattr(p,"make_app",lambda **kw:app)
    monkeypatch.setattr(p,"import_module",lambda *args:SimpleNamespace(
        run=lambda *a,**kw:calls.append((a,kw))))
    assert p.main(["--serve","--port","8765"])==0
    assert calls==[((app,),{"host":"127.0.0.1","port":8765,"workers":1,
        "reload":False,"proxy_headers":False,"access_log":False})]

@pytest.mark.parametrize("args",[["--port","0"],["--port","65536"],["--host","0.0.0.0"]])
def test_invalid_launch_arguments(args):
    with pytest.raises(SystemExit) as exc:
        p.main(args)
    assert exc.value.code==2

def test_app_failure(monkeypatch,capsys):
    monkeypatch.setattr(p,"preflight",lambda:{"ready_to_try":True})
    def fail(**kw):
        raise ImportError("private path")
    monkeypatch.setattr(p,"make_app",fail)
    assert p.main([])==1
    result=json.loads(capsys.readouterr().out)
    assert not result["app_constructed"] and not result["ready_to_try"]
    assert "private path" not in str(result)


@pytest.mark.parametrize("headers,code",[
    ({"Host":"evil.example:8000"},400),
    ({"Host":"127.0.0.1:9999"},400),
    ({"Origin":"https://evil.example"},403),
    ({"Origin":"null"},403),
    ({"Origin":"http://127.0.0.1:9999"},403),
    ({"Sec-Fetch-Site":"cross-site"},403),
    ({"Sec-Fetch-Site":"same-site"},403),
    ({"Origin":"http://127.0.0.1:8000","Sec-Fetch-Site":"same-origin"},200),
    ({"Sec-Fetch-Site":"none"},200)])
def test_local_origin_guard(headers,code):
    c=TestClient(p.make_app(),base_url="http://127.0.0.1:8000")
    r=c.get("/workspace",headers=headers)
    assert r.status_code==code

def test_guard_blocks_cross_origin_task_submission():
    c=TestClient(p.make_app(port=8765),base_url="http://127.0.0.1:8765")
    data={"kind":"sum","values":[1,2,3]}
    assert c.post("/workspace/compute/tasks",json=data,
                  headers={"Origin":"https://foreign.example"}).status_code==403
    assert c.post("/workspace/compute/tasks",json=data,
                  headers={"Origin":"http://127.0.0.1:8765"}).status_code==202

def test_duplicate_origin_rejected():
    c=TestClient(p.make_app(),base_url="http://127.0.0.1:8000")
    headers=[("Origin","http://127.0.0.1:8000"),("Origin","https://evil.example")]
    assert c.get("/workspace",headers=headers).status_code==403
