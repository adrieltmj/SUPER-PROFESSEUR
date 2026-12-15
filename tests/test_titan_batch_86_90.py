import asyncio
import pytest
from super_professeur.titan_resources import profile,startup,GIB
from super_professeur.titan_dispatch import Dispatch
from super_professeur.titan_exchange import issue
from super_professeur.titan_offline import calculate,explain
from super_professeur.storage import Store

def test_resources():
    info={"cpu_budget":8,"available_ram_bytes":8*GIB,"cuda_available":True,"gpu_free_bytes":8*GIB}
    assert profile(info,"eco",allow_accelerator=True)["workers"]==1
    assert profile(info,"eco",allow_accelerator=True)["preferred_compute"]=="cpu"
    r=profile(info,"performance",allow_accelerator=True)
    assert r["workers"]==4 and r["preferred_compute"]=="cuda_candidate"
    assert not r["npu_enabled"] and not r["energy_saving_measured"]
    assert profile({"cpu_budget":4,"available_ram_bytes":128*1024**2})["workers"]==0
    assert profile({"cpu_budget":4,"available_ram_bytes":None})["workers"]==1
    assert startup()["hardware"]["gpu_probe_performed"] is False

def task():
    return {"tool":"linear-system","inputs":{"matrix":[["2"]],"vector":["4"]}}

def test_dispatch(tmp_path):
    s=Store(str(tmp_path/"db.sqlite"));s.initialize()
    d=Dispatch(s,clock=lambda:1000);d.initialize()
    key=b"x"*32
    b=issue([task()],key,clock=lambda:1000)
    with pytest.raises(ValueError):d.execute_once(b,key)
    r=d.execute_once(b,key,allow_compute=True)
    assert r["status"]=="executed"
    second=Dispatch(s,clock=lambda:1001)
    cached=second.execute_once(b,key,allow_compute=True)
    assert cached["status"]=="cached_result" and cached["result"]==r["result"]
    with pytest.raises(ValueError):d.execute_once(b,b"y"*32,allow_compute=True)

def test_offline():
    r=calculate([task()],{"cpu_budget":2,"available_ram_bytes":2*GIB})
    assert r["status"]=="completed" and r["results"][0]["result"]["particular_solution"]==["2"]
    assert not r["network_used"]
    assert calculate([task()],{"cpu_budget":2,"available_ram_bytes":0})["status"]=="low_memory"
    r=asyncio.run(explain("linear_equation",{"a":"2","b":"3","c":"9"},"worked_example"))
    assert r["lesson"]["answer"]=="3" and not r["neural_model_used"]
