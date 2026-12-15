import pytest
from super_professeur.titan_autotune import recommend,Admission,batch,gpu_reference,npu_probe,GIB
from super_professeur.titan_resources import startup
from super_professeur.main import create_app
from super_professeur.config import Settings
from fastapi.testclient import TestClient

def test_budget():
    info={"cpu_budget":8,"available_ram_bytes":4*GIB}
    assert recommend(info,"eco")["cpu_workers"]==1
    assert recommend(info,"performance")["cpu_workers"]==4
    assert recommend(info|{"available_ram_bytes":None})["cpu_workers"]==0
    assert recommend(info|{"available_ram_bytes":1000})["cpu_workers"]==0
    assert "adaptive_batch_policy" in startup()

def test_reservations():
    a=Admission();policy=recommend({"cpu_budget":4,"available_ram_bytes":2*GIB},"balanced")
    with a.claim(policy,2):
        with pytest.raises(ValueError):
            with a.claim(policy,1):pass
    assert a.reserved==a.workers==0
    with pytest.raises(RuntimeError):
        with a.claim(policy,1):raise RuntimeError("failure")
    assert a.reserved==a.workers==0

def test_batch():
    tasks=[{"tool":"linear-system","inputs":{"matrix":[["2"]],"vector":["4"]}}]*2
    info=lambda:{"cpu_budget":2,"available_ram_bytes":2*GIB}
    with pytest.raises(ValueError):batch(tasks,probe=info)
    r=batch(tasks,"eco",allow_compute=True,probe=info)
    assert r["workers"]==1 and r["status"]=="completed"
    assert [x["result"]["particular_solution"] for x in r["results"]]==[["2"],["2"]]
    r=batch(tasks,"balanced",allow_compute=True,probe=info)
    assert r["workers"]==2 and r["status"]=="completed"
    assert [x["result"]["particular_solution"] for x in r["results"]]==[["2"],["2"]]
    assert batch(tasks,allow_compute=True,probe=lambda:{"cpu_budget":1,"available_ram_bytes":None})["status"]=="resource_budget_unavailable"

def test_accelerator_gates():
    with pytest.raises(ValueError):gpu_reference()
    with pytest.raises(ValueError):npu_probe()

def test_api(tmp_path):
    with TestClient(create_app(Settings(database=str(tmp_path/"db.sqlite")))) as c:
        path="/v3/titan/runtime/budget"
        assert c.get(path).status_code==401
        u={"username":"student","password":"long-test-password"}
        assert c.post("/auth/register",json=u).status_code==201
        h={"Authorization":"Bearer "+c.post("/auth/login",json=u).json()["access_token"]}
        r=c.get(path,params={"mode":"eco"},headers=h)
        assert r.status_code==200 and r.json()["cpu_workers"]<=1
