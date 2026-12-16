from concurrent.futures import ThreadPoolExecutor
import pytest
from test_v7_secure_transport import credentials, fingerprint
from test_v7_resilient_transport import connected
from test_v7_orchestration import make, ID, DATA, KEYS
from super_professeur import sapiens_v7_federation as f
from super_professeur.sapiens_v7_orchestration import DigestOrchestrator
from super_professeur.sapiens_v7_resilient_transport import ResilientSession, TransportFailure
from super_professeur.sapiens_v7_recovery import completed_digest, serve_recovery, recover_digest, PREFIX


def setup_job(root, credentials):
    o=make(root,fingerprint(credentials,'server'))
    j=o.prepare_digest(ID,DATA,authorized=True)
    ledger=f.DigestLedger(root/'worker.db',fingerprint(credentials,'client'),initialize=True)
    return o,j,ledger


def lost_reply(o,j,ledger,credentials):
    with connected(credentials) as (s,c), ThreadPoolExecutor(max_workers=1) as pool:
        worker=ResilientSession(s,ledger.peer_sha256)
        coord=ResilientSession(c,j['pin'],timeout=.1)
        def compute_without_reply():
            raw=worker.receive()
            ledger.execute(raw[:32].decode(),raw[32:],authorized=True)
            worker.close()
        future=pool.submit(compute_without_reply)
        with pytest.raises(TransportFailure):o.exchange(coord,ID,DATA,authorized=True)
        future.result(3)


def test_real_lost_reply_recovery_after_restart(tmp_path,credentials,monkeypatch):
    o,j,ledger=setup_job(tmp_path,credentials)
    lost_reply(o,j,ledger,credentials)
    assert o.get_job(ID)['state']=='dispatched' and o.status()['reservations']==1
    o=DigestOrchestrator(o.path,KEYS,o.pins)
    ledger=f.DigestLedger(ledger.path,ledger.peer_sha256)
    monkeypatch.setattr(f,'_digest',lambda p:pytest.fail('reexecution'))
    with connected(credentials) as (s,c), ThreadPoolExecutor(max_workers=1) as pool:
        worker=ResilientSession(s,ledger.peer_sha256)
        coord=ResilientSession(c,j['pin'])
        future=pool.submit(serve_recovery,worker,ledger,'a',KEYS['a'],authorized=True)
        done=recover_digest(o,coord,ID,authorized=True);future.result(3)
        assert worker.closed and coord.closed
    assert done['state']=='completed' and done['result']==j['expected']
    assert o.status()['reservations']==0


def test_unknown_and_uncertain_lookup_never_executes(tmp_path,monkeypatch):
    ledger=f.DigestLedger(tmp_path/'db','a'*64,initialize=True)
    def fail(p):raise RuntimeError('interrupted')
    monkeypatch.setattr(f,'_digest',fail)
    with pytest.raises(RuntimeError):ledger.execute('b'*32,b'x',authorized=True)
    monkeypatch.setattr(f,'_digest',lambda p:pytest.fail('reexecution'))
    for token in ('b'*32,'c'*32,'invalid'):
        with pytest.raises(f.TaskRefused):completed_digest(ledger,token)
    with ledger._transaction() as db:
        assert db.execute('SELECT COUNT(*) FROM tasks').fetchone()==(1,)


def test_prepared_and_unauthorized_recovery_refused(tmp_path,credentials):
    o,j,ledger=setup_job(tmp_path,credentials)
    with connected(credentials) as (s,c):
        coord=ResilientSession(c,j['pin'])
        with pytest.raises(f.TaskRefused):recover_digest(o,coord,ID)
        with pytest.raises(f.TaskRefused):recover_digest(o,coord,ID,authorized=True)
        assert coord.closed and o.get_job(ID)['state']=='prepared'
    assert o.status()['reservations']==1


def test_execution_frame_refused_on_recovery_session(tmp_path,credentials):
    o,j,ledger=setup_job(tmp_path,credentials)
    with connected(credentials) as (s,c):
        worker=ResilientSession(s,ledger.peer_sha256)
        coord=ResilientSession(c,j['pin'])
        coord.send(j['token'].encode()+DATA)
        with pytest.raises(f.TaskRefused):serve_recovery(worker,ledger,'a',KEYS['a'],authorized=True)
        assert worker.closed
    with ledger._transaction() as db:assert db.execute('SELECT COUNT(*) FROM tasks').fetchone()==(0,)


def test_invalid_receipt_retains_reservation(tmp_path,credentials):
    o,j,ledger=setup_job(tmp_path,credentials)
    lost_reply(o,j,ledger,credentials)
    with connected(credentials) as (s,c), ThreadPoolExecutor(max_workers=1) as pool:
        worker=ResilientSession(s,ledger.peer_sha256);coord=ResilientSession(c,j['pin'])
        future=pool.submit(serve_recovery,worker,ledger,'a',b'z'*32,authorized=True)
        with pytest.raises(f.TaskRefused):recover_digest(o,coord,ID,authorized=True)
        future.result(3)
    assert o.get_job(ID)['state']=='dispatched' and o.status()['reservations']==1
