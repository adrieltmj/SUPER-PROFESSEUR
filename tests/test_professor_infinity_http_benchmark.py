import json
from types import SimpleNamespace
import pytest
from super_professeur import professor_infinity_http_benchmark as b
from super_professeur.professor_infinity_resources import Hardware,MIB

@pytest.fixture(autouse=True)
def hardware(monkeypatch):
    monkeypatch.setattr(b.resources,"probe",lambda:Hardware(
        "Linux","x86_64",8,8,8192*MIB,4096*MIB,"not_detected"))

@pytest.mark.parametrize("case,body",[
    ("health",{"status":"ready"}),
    ("calculate",{"value":"11/12","exact":True}),
    ("mesh",{"vertices":[0]*266,"faces":[0]*288,"volume_pi_factor_mm3":"2304"})])
def test_fixed_loopback_request(monkeypatch,case,body):
    calls=[]
    class Connection:
        def __init__(self,host,port,timeout):
            assert host=="127.0.0.1" and port==8000 and timeout==3
        def request(self,method,path,**kw):
            calls.append(path)
        def getresponse(self):
            return SimpleNamespace(status=200,read=lambda n:json.dumps(body).encode())
        def close(self):
            calls.append("closed")
    monkeypatch.setattr(b.http.client,"HTTPConnection",Connection)
    latency,ok=b.request_case(8000,case)
    assert ok and latency>=0 and calls[-1]=="closed"
    assert calls[0].startswith("/")

@pytest.mark.parametrize("status,body",[(302,b"{}"),(200,b"bad"),(200,b'{"status":"wrong"}')])
def test_reject_invalid_response(monkeypatch,status,body):
    class Connection:
        def __init__(self,*args,**kw):pass
        def request(self,*args,**kw):pass
        def getresponse(self):
            return SimpleNamespace(status=status,read=lambda n:body)
        def close(self):pass
    monkeypatch.setattr(b.http.client,"HTTPConnection",Connection)
    assert not b.request_case(8000,"health")[1]

def test_report_and_correctness(monkeypatch):
    monkeypatch.setattr(b,"request_case",lambda port,case:(1.0,case!="mesh"))
    r=b.benchmark(rounds=3,workers=2)
    assert r["complete"] and r["completed"]==9 and r["total_errors"]==3
    assert r["workloads"]["mesh"]["errors"]==3
    assert r["workloads"]["health"]["p95_ms"]==1
    assert not r["rss_measured"] and not r["hard_deadline"]

@pytest.mark.parametrize("kwargs",[
    {"port":0},{"rounds":201},{"workers":5},{"max_seconds":121},
    {"pause_ms":1001},{"rounds":True}])
def test_bounds(kwargs):
    with pytest.raises(ValueError):
        b.benchmark(**kwargs)

def test_deadline_stops_admission(monkeypatch):
    times=iter([0.0,0.0,2.0,2.0])
    monkeypatch.setattr(b,"perf_counter",lambda:next(times))
    monkeypatch.setattr(b,"request_case",lambda *a:(1.0,True))
    r=b.benchmark(rounds=2,workers=1,max_seconds=1)
    assert not r["complete"] and r["completed"]==1

def test_percentiles():
    r=b.summarize([(float(i),True) for i in range(1,21)],2)
    assert r["p50_ms"]==10.5 and r["p95_ms"]==19 and r["requests_per_second"]==10

def test_cli_threshold(monkeypatch,capsys):
    monkeypatch.setattr(b,"request_case",lambda *a:(10.0,True))
    assert b.main(["--rounds","1","--max-p95-ms","1"])==1
    assert not json.loads(capsys.readouterr().out)["passed"]

def test_resource_policy(monkeypatch):
    monkeypatch.setattr(b.resources,"probe",lambda:Hardware(
        "Android","arm64",2,2,None,None,"not_detected"))
    with pytest.raises(ValueError):
        b.benchmark(workers=2)
