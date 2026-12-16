from concurrent.futures import ThreadPoolExecutor
import hashlib
import pytest
from test_v7_secure_transport import credentials, fingerprint
from test_v7_resilient_transport import connected
from super_professeur.sapiens_v7_orchestration import DigestOrchestrator, serve_reserved_digest, _receipt
from super_professeur.sapiens_v7_interlink import sign_receipt
from super_professeur.sapiens_v7_federation import DigestLedger, TaskRefused
from super_professeur.sapiens_v7_node_registry import MIB, NodeUnavailable
from super_professeur.sapiens_v7_resilient_transport import ResilientSession, TransportFailure

KEYS={'a':b'a'*32}; ID='1'*32; DATA=b'fixture'


def make(root,pin='b'*64):
    o=DigestOrchestrator(root/'coord.db',KEYS,{'a':pin},initialize=True)
    o.observe('a',['cpu'],1,2*MIB)
    return o


def test_binding_and_duplicate_prepare(tmp_path):
    o=make(tmp_path);j=o.prepare_digest(ID,DATA,authorized=True)
    assert o.prepare_digest(ID,DATA,authorized=True)==j
    assert o.status()['reservations']==1
    with pytest.raises(TaskRefused):o.prepare_digest(ID,b'other',authorized=True)
    with pytest.raises(NodeUnavailable):o.reserve('cpu',MIB,authorized=True)
    with pytest.raises(NodeUnavailable):o.confirm({},'',b'')


def test_real_tls_atomic_completion(tmp_path,credentials):
    o=make(tmp_path,fingerprint(credentials,'server'))
    j=o.prepare_digest(ID,DATA,authorized=True)
    ledger=DigestLedger(tmp_path/'worker.db',fingerprint(credentials,'client'),initialize=True)
    with connected(credentials) as (s,c), ThreadPoolExecutor(max_workers=1) as pool:
        worker=ResilientSession(s,fingerprint(credentials,'client'))
        coordinator=ResilientSession(c,j['pin'])
        future=pool.submit(serve_reserved_digest,worker,ledger,'a',KEYS['a'],authorized=True)
        done=o.exchange(coordinator,ID,DATA,authorized=True);future.result(3)
    assert done['state']=='completed' and done['result']==hashlib.sha256(DATA).hexdigest()
    assert o.status()['reservations']==0
    reopened=DigestOrchestrator(o.path,KEYS,o.pins)
    assert reopened.get_job(ID)==done
    assert reopened.prepare_digest(ID,DATA,authorized=True)==done


def test_interruption_and_authenticated_reconciliation(tmp_path,credentials):
    o=make(tmp_path,fingerprint(credentials,'server'));j=o.prepare_digest(ID,DATA,authorized=True)
    with connected(credentials) as (s,c):
        coordinator=ResilientSession(c,j['pin'],timeout=.05)
        with pytest.raises(TransportFailure):o.exchange(coordinator,ID,DATA,authorized=True)
    reopened=DigestOrchestrator(o.path,KEYS,o.pins)
    assert reopened.get_job(ID)['state']=='dispatched' and reopened.status()['reservations']==1
    with connected(credentials) as (s,c):
        coordinator=ResilientSession(c,j['pin'])
        with pytest.raises(TaskRefused):reopened.exchange(coordinator,ID,DATA,authorized=True)
    result=j['expected'].encode();sig=sign_receipt(_receipt('a',j['token'],result),KEYS['a'])
    with pytest.raises(TaskRefused):reopened.confirm_digest(ID,result,'0'*64)
    assert reopened.status()['reservations']==1
    done=reopened.confirm_digest(ID,result,sig)
    assert reopened.confirm_digest(ID,result,sig)==done and reopened.status()['reservations']==0


def test_wrong_result_and_prepared_receipt(tmp_path):
    o=make(tmp_path);j=o.prepare_digest(ID,DATA,authorized=True)
    result=j['expected'].encode();sig=sign_receipt(_receipt('a',j['token'],result),KEYS['a'])
    with pytest.raises(TaskRefused):o.confirm_digest(ID,result,sig)
    assert o.status()['reservations']==1


def test_concurrent_prepare_one_reservation(tmp_path):
    o=make(tmp_path);other=DigestOrchestrator(o.path,KEYS,o.pins)
    other.observe('a',['cpu'],1,2*MIB)
    with ThreadPoolExecutor(max_workers=4) as pool:
        jobs=list(pool.map(lambda x:x.prepare_digest(ID,DATA,authorized=True),[o,other]*4))
    assert len({j['token'] for j in jobs})==1 and o.status()['reservations']==1


def test_expired_and_wrong_pin_refused(tmp_path,credentials):
    o=make(tmp_path,'b'*64);o.prepare_digest(ID,DATA,authorized=True)
    with connected(credentials) as (s,c):
        coordinator=ResilientSession(c,fingerprint(credentials,'server'))
        with pytest.raises(TaskRefused):o.exchange(coordinator,ID,DATA,authorized=True)
    assert o.get_job(ID)['state']=='prepared'
    now=[0];o=DigestOrchestrator(tmp_path/'other.db',KEYS,{'a':fingerprint(credentials,'server')},initialize=True,clock=lambda:now[0])
    o.observe('a',['cpu'],1,2*MIB);o.prepare_digest(ID,DATA,authorized=True,seconds=1);now[0]=2
    with connected(credentials) as (s,c):
        coordinator=ResilientSession(c,o.pins['a'])
        with pytest.raises(TaskRefused):o.exchange(coordinator,ID,DATA,authorized=True)
    assert o.get_job(ID)['state']=='prepared' and o.status()['reservations']==1
