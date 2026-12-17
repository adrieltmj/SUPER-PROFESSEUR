import hashlib
import hmac
import sqlite3
import pytest
from logos_supreme_hardening import read_bundle, store_bundle, provenance_message
from logos_supreme_integration import CodingSession
from test_logos_supreme_execution import AUDITOR, RUNTIME, IMAGE, report, sign
from test_logos_supreme_integration import KEY, backend, evidence
from test_logos_supreme_neural import approved, server, MODEL, DIGEST
from logos_supreme_neural import ProvenanceNeuralBackend


def session(path):
    s = CodingSession({'a.py':'x=1'}, 'fix x', ['a.py'], ['a.py'], 'b'*64, IMAGE, KEY,
                      isolation_auditor_key=AUDITOR, runtime_sha256=RUNTIME, audit_path=path)
    s.model_step(backend()); s.model_step(backend('x=2'))
    return s


def bundle(s):
    j=s.test_job(); r,t=evidence(j); a=report(j,r)
    return {'job':j,'record':r,'tag':t,'audit':a,'audit_tag':sign(a)}


def accept(s,b):
    return s.accept_test(b['record'],b['tag'],isolation_report=b['audit'],isolation_tag=b['audit_tag'])


def test_durable(tmp_path):
    p=tmp_path/'proof.db'; s=session(p); b=bundle(s)
    assert accept(s,b)['durable_audit_configured']
    assert read_bundle(p,b['job']['nonce'],KEY,AUDITOR,RUNTIME)['passed']
    with pytest.raises(ValueError): store_bundle(p,b,KEY,AUDITOR,RUNTIME)


def test_bad_proof_no_storage(tmp_path):
    p=tmp_path/'proof.db'; s=session(p); b=bundle(s); b['audit_tag']='0'*64
    with pytest.raises(ValueError): accept(s,b)
    assert s.status()['test_pending'] and not p.exists()


def test_tampered_storage(tmp_path):
    p=tmp_path/'proof.db'; s=session(p); b=bundle(s); accept(s,b)
    with sqlite3.connect(p) as db:
        db.execute("UPDATE proofs SET payload=replace(payload, ?, ?)", (b['audit_tag'],'0'*64))
    with pytest.raises(ValueError): read_bundle(p,b['job']['nonce'],KEY,AUDITOR,RUNTIME)


def test_replay_blocks_transition(tmp_path):
    p=tmp_path/'proof.db'; s=session(p); b=bundle(s); store_bundle(p,b,KEY,AUDITOR,RUNTIME)
    with pytest.raises(ValueError): accept(s,b)
    assert s.status()['test_pending']


def test_legacy_ledger_refused(tmp_path):
    with pytest.raises(ValueError): CodingSession({},'fix',[],[],'b'*64,IMAGE,KEY,audit_path=tmp_path/'p.db')


def conversion(tmp_path):
    p=tmp_path/'model.gguf'; p.write_bytes(b'GGUFfixture')
    m={'archive_sha256':'b'*64,'server_sha256':DIGEST,'gguf_sha256':hashlib.sha256(p.read_bytes()).hexdigest(),
       'converter_sha256':'c'*64,'tokenizer_sha256':'d'*64}
    return p,m


def signed(m):
    return hmac.new(KEY,provenance_message(m),hashlib.sha256).hexdigest()


def neural(p,m,tag=None):
    return ProvenanceNeuralBackend('archive',MODEL,DIGEST,gguf_path=p,manifest=m,
        conversion_tag=signed(m) if tag is None else tag,conversion_key=KEY,allow_inference=True,
        output_tokens=16,total_tokens=32,send=server()[0])


def test_provenance(approved,tmp_path):
    p,m=conversion(tmp_path); b=neural(p,m)
    assert b.status()['conversion_manifest_verified'] and not b.status()['weight_equivalence_verified']
    from test_logos_supreme_integration import session as normal
    assert b.step(normal())['accepted']


@pytest.mark.parametrize('fault',['archive','server','file','signature','header'])
def test_bad_provenance(approved,tmp_path,fault):
    p,m=conversion(tmp_path); tag=None
    if fault=='archive': m['archive_sha256']='0'*64
    if fault=='server': m['server_sha256']='0'*64
    if fault=='file': p.write_bytes(b'GGUFother')
    if fault=='signature': tag='0'*64
    if fault=='header': p.write_bytes(b'wrong'); m['gguf_sha256']=hashlib.sha256(p.read_bytes()).hexdigest()
    with pytest.raises(ValueError): neural(p,m,tag)


def test_file_replaced(approved,tmp_path):
    p,m=conversion(tmp_path); b=neural(p,m); p.unlink(); p.write_bytes(b'GGUFfixture')
    from test_logos_supreme_integration import session as normal
    with pytest.raises(ValueError): b.step(normal())
    assert b.status()['calls']==0


def test_symlink(approved,tmp_path):
    p,m=conversion(tmp_path); link=tmp_path/'link'; link.symlink_to(p)
    with pytest.raises(OSError): neural(link,m)
