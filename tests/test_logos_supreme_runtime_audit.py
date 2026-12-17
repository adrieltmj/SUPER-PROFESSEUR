import json
import sqlite3
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
import pytest
from logos_supreme_hardening import read_bundle
from logos_supreme_neural import _loopback_transport, MAX_RESPONSE
from logos_supreme_integration import CodingSession
from test_logos_supreme_hardening import bundle, accept, AUDITOR, RUNTIME, IMAGE, KEY, backend


def reviewed(tmp_path, *, approve=True, failed=False):
    path = tmp_path/'audit.db'
    s = CodingSession({'a.py':'x=1'}, 'fix x', ['a.py'], ['a.py'], 'b'*64, IMAGE, KEY,
                      isolation_auditor_key=AUDITOR, runtime_sha256=RUNTIME, audit_path=path,
                      memory_path=tmp_path/'memory.db', memory_scope='f'*64)
    s.model_step(backend()); s.model_step(backend('x=2'))
    first = None
    if failed:
        from test_logos_supreme_execution import report, sign, evidence
        j=s.test_job(); r,t=evidence(j,False); a=report(j,r)
        first=j['nonce']; accept(s,{'job':j,'record':r,'tag':t,'audit':a,'audit_tag':sign(a)})
        s.model_step(backend('x=3'))
    b=bundle(s); accept(s,b); s.model_step(backend()); s.model_step(backend())
    if approve:
        s.operator_review(s.status()['candidate'], approved=True)
    return s, path, first, b['job']['nonce']


def test_missing_ledger_read_only(tmp_path):
    p=tmp_path/'absent.db'
    with pytest.raises(ValueError): read_bundle(p,'a'*64,KEY,AUDITOR,RUNTIME)
    assert not p.exists()


def test_review_refuses_deleted_proof(tmp_path):
    s,p,_,nonce=reviewed(tmp_path,approve=False)
    with sqlite3.connect(p) as db: db.execute('DELETE FROM proofs WHERE nonce=?',(nonce,))
    with pytest.raises(ValueError): s.operator_review(s.status()['candidate'],approved=True)
    assert s.status()['review_pending']


def test_memory_refuses_deleted_proof(tmp_path):
    s,p,_,nonce=reviewed(tmp_path)
    with sqlite3.connect(p) as db: db.execute('DELETE FROM proofs WHERE nonce=?',(nonce,))
    with pytest.raises(ValueError): s.remember_reviewed('fix')
    assert not (tmp_path/'memory.db').exists()


def test_learning_refuses_deleted_failure(tmp_path):
    s,p,first,_=reviewed(tmp_path,failed=True)
    assert s.learning_example('repair','fix x','x=3')['before']['job']['nonce']==first
    with sqlite3.connect(p) as db: db.execute('DELETE FROM proofs WHERE nonce=?',(first,))
    with pytest.raises(ValueError): s.learning_example('repair','fix x','x=3')


def test_intact_proof_allows_memory(tmp_path):
    s,_,_,_=reviewed(tmp_path)
    assert s.remember_reviewed('fix rounding')['stored']


@pytest.fixture
def http_server():
    class Handler(BaseHTTPRequestHandler):
        mode='ok'
        def log_message(self,*args): pass
        def do_GET(self):
            if self.mode=='redirect':
                self.send_response(302); self.send_header('Location','/api/generate'); self.end_headers(); return
            body={'duplicate':b'{"x":1,"x":2}', 'oversize':b'x'*(MAX_RESPONSE+1)}.get(self.mode,b'{"models":[]}')
            self.send_response(200); self.end_headers(); self.wfile.write(body)
        def do_POST(self):
            payload=json.loads(self.rfile.read(int(self.headers['Content-Length'])))
            self.send_response(200); self.end_headers(); self.wfile.write(json.dumps(payload).encode())
    server=HTTPServer(('127.0.0.1',0),Handler)
    thread=threading.Thread(target=server.serve_forever,daemon=True); thread.start()
    try: yield server.server_port, Handler
    finally: server.shutdown(); server.server_close(); thread.join()


def test_real_loopback_http(http_server,monkeypatch):
    port,_=http_server
    monkeypatch.setenv('http_proxy','http://127.0.0.1:1'); monkeypatch.setenv('no_proxy','')
    assert _loopback_transport(port,'/api/tags')=={'models':[]}
    assert _loopback_transport(port,'/api/generate',{'stream':False})=={'stream':False}


@pytest.mark.parametrize('mode',['redirect','duplicate','oversize'])
def test_real_http_rejects(http_server,mode):
    port,handler=http_server; handler.mode=mode
    with pytest.raises(ValueError): _loopback_transport(port,'/api/tags')


def test_unapproved_endpoint():
    with pytest.raises(ValueError): _loopback_transport(1234,'/api/pull')
