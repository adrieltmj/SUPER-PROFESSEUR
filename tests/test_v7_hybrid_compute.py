import json
import pytest
from super_professeur.sapiens_v7_hybrid_compute import run_batch, validate_batch
from super_professeur.sapiens_cpu import MODELS
from super_professeur.sapiens_v7_transport_worker import WorkerFailure


def batch():
    p={'model':MODELS[0],'revision':'a'*40,'instruction':'fixture','max_output_tokens':12}
    return {'deadline_seconds':60,'jobs':[{'id':'a','kind':'cpu','payload':p},
        {'id':'b','kind':'accelerator','payload':{'cpu':dict(p),'backend':'auto','device':0,'allow_cpu_fallback':False}}]}


def response(p):
    return {'text':'ok','provider':p['model']+'@'+p['revision']}


def test_sequential_dispatch_and_remaining_budget():
    now=[0]; calls=[]
    def invoke(cmd,raw,timeout):
        p=json.loads(raw);calls.append((cmd[-1],timeout));now[0]+=10
        return json.dumps(response(p) if 'model' in p else {'result':response(p['cpu']),
            'backend':'mps','fallback':False,'hardware_qualified':False}).encode()
    r=run_batch(batch(),authorized=True,preflight=lambda n:None,invoke=invoke,clock=lambda:now[0])
    assert calls==[('super_professeur.sapiens_v7_cpu_worker',60),('super_professeur.sapiens_v7_universal_compute',50)]
    assert [x['backend'] for x in r['records']]==['cpu','mps'] and not r['tensor_split'] and not r['hardware_qualified']


def test_authorization_and_invalid_batch_before_work():
    def forbidden(*a):pytest.fail('unexpected work')
    with pytest.raises(WorkerFailure):run_batch(batch(),preflight=forbidden)
    for patch in [{'deadline_seconds':True},{'deadline_seconds':121},{'jobs':[]},{'jobs':batch()['jobs']*3}]:
        with pytest.raises(WorkerFailure):run_batch({**batch(),**patch},authorized=True,preflight=forbidden)
    b=batch();b['jobs'][1]['id']='a'
    with pytest.raises(WorkerFailure):validate_batch(b)
    b=batch();b['jobs'].append({'id':'c','kind':'cpu','payload':dict(b['jobs'][0]['payload'],max_output_tokens=384)})
    b['jobs'][0]['payload']['max_output_tokens']=384
    with pytest.raises(WorkerFailure):validate_batch(b)


def test_stops_on_failure_without_retry():
    calls=[]
    def invoke(*args):calls.append(args);raise WorkerFailure('fixture')
    with pytest.raises(WorkerFailure):run_batch(batch(),authorized=True,preflight=lambda n:None,invoke=invoke)
    assert len(calls)==1


def test_deadline_blocks_remaining_jobs():
    now=[0];calls=[]
    def invoke(cmd,raw,timeout):calls.append(timeout);now[0]=60;return json.dumps(response(json.loads(raw))).encode()
    with pytest.raises(WorkerFailure,match='deadline'):run_batch(batch(),authorized=True,preflight=lambda n:None,invoke=invoke,clock=lambda:now[0])
    assert calls==[60]


def test_bad_identity_and_unauthorized_fallback():
    for invalid in ({'text':'ok','provider':'other'}, {'text':'','provider':'other'}):
        with pytest.raises(WorkerFailure):run_batch(batch(),authorized=True,preflight=lambda n:None,invoke=lambda *a:json.dumps(invalid).encode())
    def invoke(cmd,raw,timeout):
        p=json.loads(raw)
        return json.dumps(response(p) if 'model' in p else {'result':response(p['cpu']),
            'backend':'cpu','fallback':True,'hardware_qualified':False}).encode()
    with pytest.raises(WorkerFailure):run_batch(batch(),authorized=True,preflight=lambda n:None,invoke=invoke)


def test_rechecks_memory_for_each_job():
    calls=[]
    def preflight(n):
        calls.append(n)
        if len(calls)==2:raise RuntimeError('memory pressure')
    with pytest.raises(RuntimeError):run_batch(batch(),authorized=True,preflight=preflight,invoke=lambda c,r,t:json.dumps(response(json.loads(r))).encode())
    assert len(calls)==2
