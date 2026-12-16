import hashlib
import sqlite3
from concurrent.futures import ThreadPoolExecutor
import pytest
from super_professeur.sapiens_v7_interlink import DurableRegistry, sign_receipt
from super_professeur.sapiens_v7_node_registry import NodeUnavailable, MIB

KEYS={'a':b'a'*32,'b':b'b'*32}


def make(tmp_path):
    r=DurableRegistry(tmp_path/'state.db',KEYS,initialize=True)
    r.observe('a',['cpu'],1,2*MIB)
    r.observe('b',['cuda'],1,2*MIB)
    return r


def receipt(lease,result=b'fixture'):
    return {'node':lease.node,'token':lease.token,'result_sha256':hashlib.sha256(result).hexdigest(),'stopped':True}


def test_signed_stop_and_replay(tmp_path):
    r=make(tmp_path);a=r.reserve('cpu',MIB,authorized=True);msg=receipt(a);sig=sign_receipt(msg,KEYS['a'])
    assert r.confirm(msg,sig,b'fixture')['released']
    with pytest.raises(NodeUnavailable):r.confirm(msg,sig,b'fixture')
    assert r.status()['reservations']==0


def test_tamper_wrong_node_and_result(tmp_path):
    r=make(tmp_path);a=r.reserve('cpu',MIB,authorized=True);msg=receipt(a)
    with pytest.raises(NodeUnavailable):r.confirm(msg,sign_receipt(msg,KEYS['b']),b'fixture')
    with pytest.raises(NodeUnavailable):r.confirm(msg,sign_receipt(msg,KEYS['a']),b'tampered')
    wrong={**msg,'node':'b'}
    with pytest.raises(NodeUnavailable):r.confirm(wrong,sign_receipt(wrong,KEYS['b']),b'fixture')
    with pytest.raises(NodeUnavailable):r.confirm({**msg,'stopped':False},'a'*64,b'fixture')
    assert r.status()['reservations']==1


def test_restart_quarantine_and_recovery(tmp_path):
    r=make(tmp_path);a=r.reserve('cpu',MIB,authorized=True)
    s=DurableRegistry(r.path,KEYS);s.observe('a',['cpu'],2,4*MIB)
    assert s.status()['expired_unconfirmed']==1
    with pytest.raises(NodeUnavailable):s.reserve('cpu',MIB,authorized=True)
    msg=receipt(a);s.confirm(msg,sign_receipt(msg,KEYS['a']),b'fixture')
    assert s.reserve('cpu',MIB,authorized=True).node=='a'


def test_multiple_coordinators_no_oversubscription(tmp_path):
    r=make(tmp_path);s=DurableRegistry(r.path,KEYS);s.observe('a',['cpu'],1,2*MIB)
    def try_reserve(coordinator):
        try:return coordinator.reserve('cpu',MIB,authorized=True)
        except NodeUnavailable:return None
    with ThreadPoolExecutor(max_workers=8) as pool:
        results=list(pool.map(try_reserve,[r,s]*8))
    assert sum(x is not None for x in results)==1
    assert r.status()['reservations']==s.status()['reservations']==1


def test_missing_and_corrupt_storage_refused(tmp_path):
    with pytest.raises(NodeUnavailable):DurableRegistry(tmp_path/'absent',KEYS)
    r=make(tmp_path)
    with sqlite3.connect(r.path) as db:db.execute('DROP TABLE reservations')
    with pytest.raises(NodeUnavailable):r.reserve('cpu',MIB,authorized=True)
    with pytest.raises(FileExistsError):DurableRegistry(r.path,KEYS,initialize=True)


def test_explicit_authorization_and_distinct_keys(tmp_path):
    r=make(tmp_path)
    with pytest.raises(NodeUnavailable):r.reserve('cpu',MIB)
    with pytest.raises(ValueError):DurableRegistry(tmp_path/'other',{'a':b'x'*32,'b':b'x'*32})
    with pytest.raises(ValueError):sign_receipt({},b'short')
    assert r.status()['reservations']==0
