import asyncio
import json
import subprocess
import sys
import pytest
from super_professeur import sapiens_v7_cpu_worker as worker
from super_professeur.contracts import ModelRequest, ModelResponse
from super_professeur.providers import ProviderError
from super_professeur.sapiens_v7_compute_gate import ComputeGate
from super_professeur.sapiens_v7_titan_host import profile, MIB
from super_professeur.sapiens_v7_transport_worker import WorkerFailure


def payload():
    return {'model':worker.MODELS[0], 'revision':'a'*40, 'instruction':'fixture', 'max_output_tokens':12}


def test_validation():
    assert worker.validate(payload()).max_output_tokens == 12
    for change in [{'model':'unknown'}, {'revision':'main'}, {'instruction':' '}, {'instruction':'x'*12001},
                   {'max_output_tokens':385}, {'max_output_tokens':True}, {'allow_download':True}]:
        with pytest.raises(WorkerFailure):worker.validate({**payload(),**change})


def test_execute_preflight_then_local_model():
    p=payload(); calls=[]
    class Fake:
        def __init__(self,name,revision,allow_download):
            calls.append((name,revision,allow_download))
        def _generate(self,request):
            assert request == ModelRequest('fixture',12)
            return ModelResponse('ok',p['model']+'@'+p['revision'])
    assert worker.execute(p,lambda n:calls.append(n),Fake)['text']=='ok'
    assert calls==[p['model'],(p['model'],p['revision'],False)]
    def blocked(n):raise RuntimeError('no memory')
    with pytest.raises(RuntimeError):worker.execute(p,blocked,Fake)
    assert len(calls)==2


def test_parent_protocol_and_preflight(monkeypatch):
    p=payload(); calls=[]
    monkeypatch.setattr(worker,'require_cpu_preflight',lambda n:calls.append(n))
    def invoke(cmd,raw,timeout):
        assert cmd==[sys.executable,'-m','super_professeur.sapiens_v7_cpu_worker']
        assert json.loads(raw)==p and timeout==120
        return json.dumps({'text':'ok','provider':p['model']+'@'+p['revision']}).encode()
    monkeypatch.setattr(worker,'_invoke',invoke)
    assert worker.supervised_generate(p).text=='ok' and calls==[p['model']]
    monkeypatch.setattr(worker,'_invoke',lambda *a:b'{"text":"ok","provider":"other"}')
    with pytest.raises(WorkerFailure):worker.supervised_generate(p)


def test_real_child_rejects_without_loading_model():
    r=subprocess.run([sys.executable,'-m','super_professeur.sapiens_v7_cpu_worker'],input=b'{"instruction":"private-fixture"}',capture_output=True,timeout=5)
    assert r.returncode==2 and r.stdout==b'' and b'private-fixture' not in r.stderr


def test_provider_exclusive_and_token_cap():
    p=payload(); gate=ComputeGate(lambda:profile(4,4096*MIB))
    def runner(data):
        assert gate.snapshot()['exclusive']
        assert data['max_output_tokens']==384
        return ModelResponse('ok',p['model']+'@'+p['revision'])
    try:
        model=worker.SupervisedCPUModel(p['model'],p['revision'],gate=gate,runner=runner)
        assert asyncio.run(model.generate(ModelRequest('fixture',512))).text=='ok'
        model.runner=lambda data: (_ for _ in ()).throw(WorkerFailure('private'))
        with pytest.raises(ProviderError,match='Supervised CPU operation failed') as err:
            asyncio.run(model.generate(ModelRequest('fixture',512)))
        assert 'private' not in str(err.value)
    finally:gate.close()
