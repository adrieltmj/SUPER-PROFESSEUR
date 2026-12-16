import hashlib
from concurrent.futures import ThreadPoolExecutor
import pytest
from test_v7_secure_transport import credentials, fingerprint
from test_v7_resilient_transport import connected
from super_professeur import sapiens_v7_federation as f
from super_professeur.sapiens_v7_resilient_transport import ResilientSession

TOKEN='a'*32
PIN='b'*64


def make(tmp_path):
    return f.DigestLedger(tmp_path/'tasks.db',PIN,initialize=True)


def test_durable_result_and_conflicting_payload(tmp_path,monkeypatch):
    ledger=make(tmp_path)
    expected=hashlib.sha256(b'fixture').hexdigest()
    assert ledger.execute(TOKEN,b'fixture',authorized=True)==expected
    reopened=f.DigestLedger(ledger.path,PIN)
    monkeypatch.setattr(f,'_digest',lambda p:pytest.fail('duplicate execution'))
    assert reopened.execute(TOKEN,b'fixture',authorized=True)==expected
    with pytest.raises(f.TaskRefused):reopened.execute(TOKEN,b'changed',authorized=True)


def test_uncertain_claim_never_retried(tmp_path,monkeypatch):
    ledger=make(tmp_path)
    def fail(p):raise RuntimeError('fixture interruption')
    monkeypatch.setattr(f,'_digest',fail)
    with pytest.raises(RuntimeError):ledger.execute(TOKEN,b'fixture',authorized=True)
    reopened=f.DigestLedger(ledger.path,PIN)
    monkeypatch.setattr(f,'_digest',lambda p:pytest.fail('uncertain retry'))
    with pytest.raises(f.TaskRefused):reopened.execute(TOKEN,b'fixture',authorized=True)


def test_concurrent_claim_once(tmp_path,monkeypatch):
    ledger=make(tmp_path);other=f.DigestLedger(ledger.path,PIN);calls=[]
    def digest(p):calls.append(p);return hashlib.sha256(p).hexdigest()
    monkeypatch.setattr(f,'_digest',digest)
    def attempt(l):
        try:return l.execute(TOKEN,b'fixture',authorized=True)
        except f.TaskRefused:return None
    with ThreadPoolExecutor(max_workers=8) as pool:
        results=list(pool.map(attempt,[ledger,other]*8))
    assert len(calls)==1 and any(results)
    assert all(x is None or x==hashlib.sha256(b'fixture').hexdigest() for x in results)


def test_bounds_and_authorization(tmp_path,monkeypatch):
    ledger=make(tmp_path);monkeypatch.setattr(f,'MAX_TASKS',1)
    with pytest.raises(f.TaskRefused):ledger.execute(TOKEN,b'a')
    for token,data in [('invalid',b'a'),(TOKEN,b''),(TOKEN,b'x'*(f.MAX_PAYLOAD+1))]:
        with pytest.raises(f.TaskRefused):ledger.execute(token,data,authorized=True)
    ledger.execute(TOKEN,b'a',authorized=True)
    with pytest.raises(f.TaskRefused):ledger.execute('c'*32,b'a',authorized=True)
    with pytest.raises(f.TaskRefused):f.DigestLedger(ledger.path,'c'*64)
    with pytest.raises(f.TaskRefused):f.DigestLedger(tmp_path/'missing.db',PIN)


def test_real_tls_exchange_across_sessions(tmp_path,credentials,monkeypatch):
    pin=fingerprint(credentials,'client')
    ledger=f.DigestLedger(tmp_path/'tasks.db',pin,initialize=True)
    calls=[]
    def digest(p):calls.append(p);return hashlib.sha256(p).hexdigest()
    monkeypatch.setattr(f,'_digest',digest)
    for _ in range(2):
        with connected(credentials) as (s,c):
            a=ResilientSession(s,pin);b=ResilientSession(c,fingerprint(credentials,'server'))
            b.send(TOKEN.encode()+b'fixture');f.serve_digest(a,ledger,authorized=True)
            assert b.receive()==TOKEN.encode()+hashlib.sha256(b'fixture').hexdigest().encode()
    assert calls==[b'fixture']


def test_session_pin_and_malformed_frame(tmp_path,credentials):
    ledger=make(tmp_path);pin=fingerprint(credentials,'client')
    with connected(credentials) as (s,c):
        a=ResilientSession(s,pin)
        with pytest.raises(f.TaskRefused):f.serve_digest(a,ledger,authorized=True)
    ledger=f.DigestLedger(tmp_path/'other.db',pin,initialize=True)
    with connected(credentials) as (s,c):
        a=ResilientSession(s,pin);b=ResilientSession(c,fingerprint(credentials,'server'))
        b.send(b'invalid')
        with pytest.raises(f.TaskRefused):f.serve_digest(a,ledger,authorized=True)
        assert a.closed
