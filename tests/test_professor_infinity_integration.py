import pytest
from fastapi.testclient import TestClient
from super_professeur import professor_infinity_resources as resources
from super_professeur.logos_omega_teaching_api import create_app

@pytest.mark.parametrize("mode",["eco","balanced","performance"])
def test_resources_dashboard(monkeypatch,mode):
    h=resources.Hardware("Android","arm64",8,6,8192*resources.MIB,
                         4096*resources.MIB,"not_detected")
    monkeypatch.setattr(resources,"probe",lambda:h)
    c=TestClient(create_app(offline=True))
    response=c.get("/workspace/resources",params={"mode":mode})
    assert response.status_code==200
    result=response.json()
    assert result["hardware"]["usable_cpus"]==6
    assert result["policy"]==resources.plan(h,mode)
    assert result["policy"]["advisory_only"]
    assert not result["policy"]["gpu_enabled"]
    assert not result["policy"]["remote_enabled"]

def test_invalid_resource_mode():
    c=TestClient(create_app(offline=True))
    assert c.get("/workspace/resources?mode=unknown").status_code==422

def test_resource_probe_failure(monkeypatch):
    def fail():
        raise OSError("private details")
    monkeypatch.setattr(resources,"probe",fail)
    c=TestClient(create_app(offline=True))
    r=c.get("/workspace/resources")
    assert r.status_code==503
    assert "private details" not in r.text

def test_dashboard_markup():
    c=TestClient(create_app(offline=True))
    page=c.get("/workspace").text
    for key in ("resource-refresh","resource-status","offline-status","backup-export","backup-import"):
        assert 'id="'+key+'"' in page
    assert "Recommandations" in c.get("/workspace.js").text
