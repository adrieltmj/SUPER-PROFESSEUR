import pytest
from fastapi.testclient import TestClient
from super_professeur.titan_extreme import adaptive,model_budget,guarded_batch
from super_professeur.titan_confidential import encrypt_packet,decrypt_packet
from super_professeur.titan_exchange import issue,run,verify
from super_professeur.titan_autotune import Admission
from super_professeur.titan_thermal import qualification
from super_professeur.main import create_app
from super_professeur.config import Settings

GIB=1024**3
INFO={"cpu_budget":8,"available_ram_bytes":4*GIB}
TASK={"tool":"linear-system","inputs":{"matrix":[["2"]],"vector":["4"]}}

def test_dynamic():
    assert adaptive(INFO,[{"temperature_c":50}],"performance")["cpu_workers"]==4
    assert adaptive(INFO,[],"performance")["cpu_workers"]==1
    assert not adaptive(INFO,[{"temperature_c":90}])["new_work_allowed"]
    assert not adaptive(INFO|{"available_ram_bytes":0},[])["new_work_allowed"]
    sensors=iter([[{"temperature_c":50}],[{"temperature_c":90}]])
    r=guarded_batch([TASK,TASK],allow_compute=True,probe=lambda:INFO,sensor_probe=lambda:next(sensors),admission=Admission())
    assert r["stop_reason"]=="thermal_pause" and r["remaining_tasks"]==1
    assert r["results"][0]["result"]["particular_solution"]==["2"]
    assert qualification(allow_compute=True,probe=lambda:INFO|{"available_ram_bytes":0},sensor_probe=lambda:[])["status"]=="resource_budget_unavailable"

def test_memory():
    r=model_budget(7_000_000_000,4,32,8,128,4096,1,16,16*GIB)
    assert r["weight_bytes_lower_bound"]==3_500_000_000
    assert r["kv_cache_bytes_estimate"]==536870912
    assert r["within_estimated_budget"] and not r["actual_memory_fit_certified"]
    assert not model_budget(7_000_000_000,4,32,8,128,4096,1,16,4*GIB)["within_estimated_budget"]

def test_confidential():
    enc=b"a"*32;auth=b"b"*32;clock=lambda:100
    job=issue([TASK],auth,clock=clock)
    raw=encrypt_packet(job,"job","worker1",enc,auth)
    assert decrypt_packet(raw,"job","worker1",enc,auth)==job
    assert encrypt_packet(job,"job","worker1",enc,auth)!=raw
    with pytest.raises(ValueError):decrypt_packet(raw,"job","worker2",enc,auth)
    with pytest.raises(ValueError):decrypt_packet(raw[:-1]+bytes([raw[-1]^1]),"job","worker1",enc,auth)
    with pytest.raises(ValueError):decrypt_packet(raw,"job","worker1",b"c"*32,auth)
    result=run(job,auth,allow_compute=True,clock=clock)
    packet=encrypt_packet(result,"result","worker1",enc,auth)
    assert verify(job,decrypt_packet(packet,"result","worker1",enc,auth),auth,clock=clock)["results"][0]["status"]=="success"

def test_api(tmp_path):
    with TestClient(create_app(Settings(database=str(tmp_path/"db.sqlite")))) as c:
        root="/v3/titan/extreme"
        assert c.get(root+"/runtime").status_code==401
        u={"username":"student","password":"long-test-password"}
        assert c.post("/auth/register",json=u).status_code==201
        h={"Authorization":"Bearer "+c.post("/auth/login",json=u).json()["access_token"]}
        assert c.get(root+"/runtime",headers=h).status_code==200
        data={"parameters":135000000,"weight_bits":8,"layers":30,"kv_heads":4,"head_dim":64,"context_tokens":1024,"batch_size":1,"kv_bits":16,"available_bytes":4*GIB}
        assert c.post(root+"/model-budget",headers=h,json=data).status_code==200
        assert c.post(root+"/model-budget",headers=h,json=data|{"weight_bits":3}).status_code==422
