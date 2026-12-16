import asyncio
import json
import subprocess
import sys
import time
import pytest
from super_professeur import sapiens_v7_transport_worker as worker
from super_professeur.providers import LocalModel, ProviderError
from super_professeur.contracts import ModelRequest
from super_professeur.sapiens_v7_compute_gate import ComputeGate
from super_professeur.sapiens_v7_titan_host import profile, MIB


def payload():
    return {'model':'fixture','prompt':'test','stream':False,'options':{'num_predict':12}}


def test_worker_validation():
    worker._validate(payload())
    for change in [{'model':'bad space'},{'stream':True},{'prompt':'x'*12001},
                   {'options':{'num_predict':True}},{'url':'http://example.invalid'}]:
        with pytest.raises(worker.WorkerFailure):worker._validate({**payload(),**change})


def test_real_child_timeout_and_recovery(tmp_path):
    marker=tmp_path/'late'
    cmd=[sys.executable,'-c','import sys,time,pathlib;time.sleep(0.7);pathlib.Path(sys.argv[1]).touch()',str(marker)]
    with pytest.raises(worker.WorkerFailure,match='deadline'):
        worker._invoke(cmd,b'',.1)
    assert worker._invoke([sys.executable,'-c','print("recovered")'],b'',2).strip()==b'recovered'
    time.sleep(.8)
    assert not marker.exists()


def test_child_crash_and_oversized_response():
    for cmd in ['raise SystemExit(3)', 'print("x"*160001)']:
        with pytest.raises(worker.WorkerFailure):worker._invoke([sys.executable,'-c',cmd],b'',2)


def test_fixed_worker_invalid_request_no_network():
    r=subprocess.run([sys.executable,'-m','super_professeur.sapiens_v7_transport_worker'],input=b'{"secret":"fixture"}',capture_output=True,timeout=3)
    assert r.returncode==2 and r.stdout==b'' and b'fixture' not in r.stderr


def test_isolated_transport_protocol(monkeypatch):
    def fake(command,data,timeout):
        assert command==[sys.executable,'-m','super_professeur.sapiens_v7_transport_worker']
        assert json.loads(data)==payload() and timeout==16
        return b'{"response":"fixture","done":true}'
    monkeypatch.setattr(worker,'_invoke',fake)
    assert worker.isolated_transport(payload())['response']=='fixture'
    monkeypatch.setattr(worker,'_invoke',lambda *a:b'{"unexpected":true}')
    with pytest.raises(worker.WorkerFailure):worker.isolated_transport(payload())


def test_provider_failure_mapping():
    def fail(p):raise worker.WorkerFailure('Local worker failed')
    gate=ComputeGate(lambda:profile(2,2048*MIB))
    try:
        with pytest.raises(ProviderError,match='Local worker failed'):
            asyncio.run(LocalModel('fixture',fail,gate=gate).generate(ModelRequest('fixture')))
        assert LocalModel('fixture').send is worker.isolated_transport
    finally:gate.close()
