import hashlib
import ssl
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack
import pytest
from test_v7_secure_transport import credentials, contexts, fingerprint
from super_professeur.sapiens_v7_neural_network import (NeuralLedger, NeuralCoordinator, TaskRefused, pinned_connector, validate, wire, parse, receipt, run_neural)
from super_professeur.sapiens_v7_neural_service import NeuralWorkerService
from super_professeur.sapiens_v7_interlink import sign_receipt
from super_professeur.sapiens_v7_node_registry import MIB

MODEL='HuggingFaceTB/SmolLM2-135M-Instruct'; REV='a'*40
KEY=b'k'*32; JID='1'*32
P=dict(model=MODEL,revision=REV,instruction='fixture',max_output_tokens=12,backend='cpu',device=0)
ALLOW=[(MODEL,REV,'cpu',0)]


def result(p,text='fixture result'):
    return dict(text=text,provider=p['model']+'@'+p['revision'],backend=p['backend'])


def local(root,credentials,runner,node='a',key=KEY):
    server,client=contexts(credentials)
    ledger=NeuralLedger(root/(node+'-worker.db'),fingerprint(credentials,'client'),ALLOW,initialize=True,runner=runner)
    service=NeuralWorkerService('127.0.0.1',0,server,ledger,node,key,authorized=True,timeout=1)
    stop=threading.Event();thread=threading.Thread(target=service.serve,args=(stop,));thread.start()
    return ledger,service,client,stop,thread


def test_real_tcp_automatic_recovery_without_reexecution(tmp_path,credentials):
    calls=[]
    def slow(p):
        calls.append(p);time.sleep(1.15);return result(p)
    ledger,service,client,stop,thread=local(tmp_path,credentials,slow)
    pin=fingerprint(credentials,'server')
    try:
        o=NeuralCoordinator(tmp_path/'coordinator.db',{'a':KEY},{'a':pin},initialize=True)
        o.observe('a',['cpu'],1,2048*MIB);o.prepare(JID,P,1024*MIB,authorized=True)
        connect=pinned_connector({'a':('127.0.0.1',service.address[1],'server',pin)},client,authorized=True,timeout=1)
        attempts=[]
        def counted(*args):attempts.append(args);return connect(*args)
        assert o.run(JID,P,counted,authorized=True,attempts=5,pause=lambda _:time.sleep(.12))==result(P)
        assert len(calls)==1 and len(attempts)>=2 and o.status()['reservations']==0
        reopened=NeuralCoordinator(o.path,{'a':KEY},{'a':pin})
        assert reopened.run(JID,P,lambda *a:pytest.fail('reconnection on completed'),authorized=True)==result(P)
    finally:stop.set();thread.join(5)
    assert not thread.is_alive()


def test_uncertain_worker_does_not_run_again(tmp_path):
    calls=[]
    def crash(p):calls.append(p);raise RuntimeError('fixture failure')
    ledger=NeuralLedger(tmp_path/'worker.db','a'*64,ALLOW,initialize=True,runner=crash)
    with pytest.raises(RuntimeError):ledger.execute(JID,P,authorized=True)
    other=NeuralLedger(ledger.path,'a'*64,ALLOW,runner=lambda p:pytest.fail('duplicate'))
    assert other.recover(JID,validate(P)) is None
    with pytest.raises(TaskRefused):other.execute(JID,P,authorized=True)
    assert len(calls)==1


def test_worker_allowlist_and_message_validation(tmp_path):
    ledger=NeuralLedger(tmp_path/'worker.db','a'*64,ALLOW,initialize=True,runner=lambda p:pytest.fail('unauthorized'))
    for p in ({**P,'revision':'b'*40},{**P,'backend':'cuda'}, {**P,'max_output_tokens':True}):
        with pytest.raises(TaskRefused):ledger.execute(JID,p,authorized=True)
    with pytest.raises(TaskRefused):ledger.execute(JID,P)
    for raw in (b'{"a":1,"a":2}',b'{"a":NaN}',b'x'*131073):
        with pytest.raises(TaskRefused):parse(raw)


def test_bad_authentication_no_retry(tmp_path,credentials):
    pin=fingerprint(credentials,'server')
    o=NeuralCoordinator(tmp_path/'coord.db',{'a':KEY},{'a':pin},initialize=True)
    o.observe('a',['cpu'],1,2048*MIB);o.prepare(JID,P,1024*MIB,authorized=True)
    calls=[]
    def fail(*args):calls.append(args);raise ssl.SSLError('identity')
    with pytest.raises(ssl.SSLError):o.run(JID,P,fail,authorized=True,pause=lambda _:None)
    assert len(calls)==1 and o.get(JID)['state']=='prepared'
    assert o.cancel_prepared(JID,authorized=True)['state']=='cancelled' and o.status()['reservations']==0
    with pytest.raises(TaskRefused):o.run(JID,P,fail,authorized=True)


def test_real_two_node_parallel_neural_operations(tmp_path,credentials):
    torch=pytest.importorskip('torch')
    # Actual deterministic neural computation with a tiny fixed layer, not SAPIENS weights.
    model=torch.nn.Linear(2,1,bias=False)
    with torch.no_grad():model.weight.copy_(torch.tensor([[2.,3.]]))
    barrier=threading.Barrier(2,timeout=4);calls=[]
    def neural(p):
        barrier.wait();calls.append(p['instruction'])
        with torch.inference_mode():y=model(torch.tensor([float(p['instruction']),1.])).item()
        return result(p,str(y))
    # Create a second CA fixture with a distinct server identity by reusing the fixture factory.
    # Distinct peer pins are mandatory; use separate certificates from the same trusted CA.
    import subprocess
    root=credentials
    def openssl(*args):subprocess.run(['openssl',*args],cwd=root,check=True,capture_output=True,timeout=5)
    openssl('req','-new','-newkey','ec','-pkeyopt','ec_paramgen_curve:P-256','-nodes','-keyout','second.key','-out','second.csr','-subj','/CN=second')
    (root/'second.ext').write_text('basicConstraints=CA:FALSE\nextendedKeyUsage=serverAuth\nsubjectAltName=DNS:second\n')
    openssl('x509','-req','-in','second.csr','-CA','ca.pem','-CAkey','ca.key','-CAcreateserial','-out','second.pem','-days','1','-extfile','second.ext')
    from super_professeur.sapiens_v7_secure_transport import tls_context
    ledger,a,client,stop_a,thread_a=local(tmp_path,credentials,neural)
    pin_a=fingerprint(root,'server');pin_b=fingerprint(root,'second');key_b=b'b'*32
    stop_b=threading.Event();thread_b=None
    try:
        ledger_b=NeuralLedger(tmp_path/'b-worker.db',fingerprint(root,'client'),ALLOW,initialize=True,runner=neural)
        ctx=tls_context(server=True,ca=root/'ca.pem',certificate=root/'second.pem',private_key=root/'second.key')
        b=NeuralWorkerService('127.0.0.1',0,ctx,ledger_b,'b',key_b,authorized=True,timeout=2)
        thread_b=threading.Thread(target=b.serve,args=(stop_b,));thread_b.start()
        o=NeuralCoordinator(tmp_path/'coord.db',{'a':KEY,'b':key_b},{'a':pin_a,'b':pin_b},initialize=True)
        for node in ('a','b'):o.observe(node,['cpu'],1,2048*MIB)
        conn=pinned_connector({'a':('127.0.0.1',a.address[1],'server',pin_a),'b':('127.0.0.1',b.address[1],'second',pin_b)},client,authorized=True,timeout=2)
        jobs=[(JID,{**P,'instruction':'2'},1024*MIB),('2'*32,{**P,'instruction':'4'},1024*MIB)]
        records=o.batch(jobs,conn,authorized=True,workers=2)
        assert [r['result']['text'] for r in records]==['7.0','11.0']
        assert set(calls)=={'2','4'} and o.status()['reservations']==0
        assert {o.get(j[0])['node'] for j in jobs}=={'a','b'}
    finally:
        stop_a.set();stop_b.set();thread_a.join(5)
        if thread_b is not None:thread_b.join(5)
    assert not thread_a.is_alive() and not thread_b.is_alive()


def test_adapter_calls_existing_supervised_engines(monkeypatch):
    import sys
    from types import SimpleNamespace
    monkeypatch.setitem(sys.modules,'super_professeur.sapiens_v7_cpu_worker',SimpleNamespace(supervised_generate=lambda p:SimpleNamespace(text='cpu',provider=p['model']+'@'+p['revision'])))
    assert run_neural(P)==result(P,'cpu')
    def gpu(p,*,authorized):
        assert authorized and p['allow_cpu_fallback'] is False
        return {'result':{'text':'gpu','provider':MODEL+'@'+REV},'backend':'cuda'}
    monkeypatch.setitem(sys.modules,'super_professeur.sapiens_v7_universal_compute',SimpleNamespace(run_experiment=gpu))
    assert run_neural({**P,'backend':'cuda'})==result({**P,'backend':'cuda'},'gpu')
