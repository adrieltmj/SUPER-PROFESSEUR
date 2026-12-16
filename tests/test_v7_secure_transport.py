import hashlib
import shutil
import ssl
import subprocess
import pytest
from super_professeur.sapiens_v7_secure_transport import tls_context, require_peer, SessionFrames, MAX_FRAME


@pytest.fixture(scope='module')
def credentials(tmp_path_factory):
    if not shutil.which('openssl'):
        pytest.skip('OpenSSL command required for ephemeral test certificates')
    root=tmp_path_factory.mktemp('tls')
    def run(*args):
        subprocess.run(['openssl',*args],cwd=root,check=True,capture_output=True,timeout=10)
    run('req','-x509','-newkey','ec','-pkeyopt','ec_paramgen_curve:P-256','-nodes','-keyout','ca.key','-out','ca.pem','-subj','/CN=Fixture CA','-days','1','-addext','basicConstraints=critical,CA:TRUE')
    for name,usage in [('server','serverAuth'),('client','clientAuth')]:
        run('req','-new','-newkey','ec','-pkeyopt','ec_paramgen_curve:P-256','-nodes','-keyout',name+'.key','-out',name+'.csr','-subj','/CN='+name)
        (root/(name+'.ext')).write_text('basicConstraints=CA:FALSE\nextendedKeyUsage='+usage+'\nsubjectAltName=DNS:'+name+'\n')
        run('x509','-req','-in',name+'.csr','-CA','ca.pem','-CAkey','ca.key','-CAcreateserial','-out',name+'.pem','-days','1','-extfile',name+'.ext')
    return root


def contexts(root):
    return [tls_context(server=n=='server',ca=root/'ca.pem',certificate=root/(n+'.pem'),private_key=root/(n+'.key')) for n in ('server','client')]


def handshake(server,client,hostname='server'):
    si,so,ci,co=[ssl.MemoryBIO() for _ in range(4)]
    s=server.wrap_bio(si,so,server_side=True)
    c=client.wrap_bio(ci,co,server_hostname=hostname)
    done=[False,False]
    for _ in range(30):
        for i,conn in enumerate((s,c)):
            if not done[i]:
                try:conn.do_handshake();done[i]=True
                except ssl.SSLWantReadError:pass
        si.write(co.read());ci.write(so.read())
        if all(done):return s,c,si,co
    raise AssertionError('Handshake did not finish')


def fingerprint(root,name):
    return hashlib.sha256(ssl.PEM_cert_to_DER_cert((root/(name+'.pem')).read_text())).hexdigest()


def test_mutual_tls_and_encrypted_exchange(credentials):
    s,c,si,co=handshake(*contexts(credentials))
    assert require_peer(s,fingerprint(credentials,'client'))==fingerprint(credentials,'client')
    assert require_peer(c,fingerprint(credentials,'server'))==fingerprint(credentials,'server')
    payload=SessionFrames().encode(b'fixture confidential payload')
    c.write(payload);wire=co.read();assert b'fixture confidential payload' not in wire
    si.write(wire);assert SessionFrames().decode(s.read())==b'fixture confidential payload'


def test_hostname_and_missing_client_certificate(credentials):
    s,c=contexts(credentials)
    with pytest.raises(ssl.SSLError):handshake(s,c,'other')
    c=ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT);c.load_verify_locations(cafile=credentials/'ca.pem')
    with pytest.raises(ssl.SSLError):handshake(s,c)


def test_wrong_peer_fingerprint(credentials):
    s,c,*_=handshake(*contexts(credentials))
    with pytest.raises(ssl.SSLError):require_peer(s,fingerprint(credentials,'server'))
    with pytest.raises(ValueError):require_peer(c,'invalid')


def test_frame_replay_and_poisoned_session():
    a,b=SessionFrames(),SessionFrames();frame=a.encode(b'a')
    assert b.decode(frame)==b'a'
    with pytest.raises(ValueError):b.decode(frame)
    with pytest.raises(ValueError):b.decode(a.encode(b'b'))


def test_frame_bounds_and_truncation():
    for payload in (b'',b'x'*(MAX_FRAME+1),'text'):
        with pytest.raises(ValueError):SessionFrames().encode(payload)
    frame=SessionFrames().encode(b'abc')
    with pytest.raises(ValueError):SessionFrames().decode(frame[:-1])
    with pytest.raises(ValueError):SessionFrames().decode(frame+b'x')


def test_explicit_credentials_required():
    with pytest.raises(ValueError):tls_context(server=False,ca=None,certificate=None,private_key=None)
