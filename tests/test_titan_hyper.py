import pytest
from super_professeur.titan_gpu import prepare,choose_device,residual
from super_professeur.titan_exchange import issue,run,verify
KEY=b"k"*32
def task():
    return {"tool":"linear-system","inputs":{"matrix":[["2"]],"vector":["4"]}}
def test_gpu_policy():
    assert choose_device(64,True,1024**3,True)=="cuda:0"
    assert choose_device(64,True,1024**3,False)=="cpu"
    assert choose_device(12,True,1024**3,True)=="cpu"
    a,b=prepare([["2"]],["4"])
    assert residual(a,b,[2])==(0,0)
    assert residual(a,b,[1])[0]==2
    with pytest.raises(ValueError):prepare([["1/0"]],["1"])
def test_exchange():
    j=issue([task()],KEY,clock=lambda:100)
    with pytest.raises(ValueError):run(j,KEY,clock=lambda:101)
    r=run(j,KEY,allow_compute=True,clock=lambda:101)
    result=verify(j,r,KEY,clock=lambda:2000)
    assert result["results"][0]["result"]["particular_solution"]==["2"]
    assert not result["independent_execution_verified"]
    with pytest.raises(ValueError):verify(j,r,b"z"*32,clock=lambda:2000)
    with pytest.raises(ValueError):run(j,KEY,allow_compute=True,clock=lambda:1000)
    r["body"]["results"][0]["result"]["particular_solution"]=["9"]
    with pytest.raises(ValueError):verify(j,r,KEY,clock=lambda:2000)
def test_binding():
    j=issue([task()],KEY,clock=lambda:100)
    other=issue([task()],KEY,clock=lambda:100)
    r=run(j,KEY,allow_compute=True,clock=lambda:101)
    with pytest.raises(ValueError):verify(other,r,KEY,clock=lambda:102)
    with pytest.raises(ValueError):issue([task()]*5,KEY)
