import pytest
from super_professeur.titan_distributed import distribute,collect
from super_professeur.titan_exchange import run
from super_professeur.titan_quantized import quantize,infer,qualify
from super_professeur.titan_thermal import policy,qualification,temperatures
from super_professeur.main import create_app
from super_professeur.config import Settings
from fastapi.testclient import TestClient

def test_distributed():
    keys={"a":b"a"*32,"b":b"b"*32};coord=b"c"*32;clock=lambda:100
    tasks=[{"tool":"linear-system","inputs":{"matrix":[["2"]],"vector":[str(i*2)]}} for i in range(1,6)]
    m=distribute(tasks,keys,coord,clock=clock)
    responses={r["worker"]:run(r["bundle"],keys[r["worker"]],allow_compute=True,clock=clock) for r in m["body"]["assignments"]}
    r=collect(m,responses,keys,coord,clock=clock)
    assert [v["result"]["particular_solution"] for v in r["results"]]==[[str(i)] for i in range(1,6)]
    with pytest.raises(ValueError):collect(m,{"a":responses["a"]},keys,coord,clock=clock)
    with pytest.raises(ValueError):collect(m,{"a":responses["b"],"b":responses["a"]},keys,coord,clock=clock)
    with pytest.raises(ValueError):distribute(tasks,keys,keys["a"],clock=clock)

def test_quantized():
    w=[["1","1/3"],["0","0"]];b=["1","2"]
    m=quantize(w,b);r=infer(m,["2","3"])
    assert r["outputs"][1]=="2" and not r["network_used"]
    assert qualify(w,b,[["2","3"],["-1","2"]])["all_bounds_passed"]
    with pytest.raises(ValueError):infer(m|{"bias":["0","0"]},["2","3"])

def test_thermal(tmp_path):
    info={"cpu_budget":8,"available_ram_bytes":8*1024**3}
    assert policy(info,[],"performance")["cpu_workers"]==1
    assert policy(info,[{"temperature_c":80}],"performance")["cpu_workers"]==1
    assert policy(info,[{"temperature_c":90}],"performance")["pause_new_batches"]
    p=tmp_path/"thermal_zone0";p.mkdir();(p/"type").write_text("cpu-thermal");(p/"temp").write_text("65000")
    assert temperatures(tmp_path)[0]["temperature_c"]==65
    with pytest.raises(ValueError):qualification()
    r=qualification(allow_compute=True,iterations=3,probe=lambda:info,sensor_probe=lambda:[])
    assert r["correct"]==3 and r["energy_joules"] is None

def test_api(tmp_path):
    with TestClient(create_app(Settings(database=str(tmp_path/"db.sqlite")))) as c:
        path="/v3/titan/runtime/thermal"
        assert c.get(path).status_code==401
        u={"username":"student","password":"long-test-password"}
        assert c.post("/auth/register",json=u).status_code==201
        h={"Authorization":"Bearer "+c.post("/auth/login",json=u).json()["access_token"]}
        r=c.get(path,headers=h)
        assert r.status_code==200 and r.json()["energy_measured"] is False
