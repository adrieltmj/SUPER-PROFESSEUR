import hashlib
import hmac
import json
import os
import pytest
from logos_neural_store import audit_store, check_unchanged, StoreNeuralBackend, MODEL, CONFIG, MEDIA
from logos_supreme_hardening import provenance_message
from logos_runtime_probe import probe, NAMESPACES
from test_logos_supreme_integration import session
from test_logos_supreme_neural import approved


def fixture(tmp_path):
    blobs=tmp_path/'blobs'; blobs.mkdir()
    def layer(media, data):
        digest=hashlib.sha256(data).hexdigest(); (blobs/('sha256-'+digest)).write_bytes(data)
        return {'mediaType':media,'digest':'sha256:'+digest,'size':len(data)}
    model=layer(MODEL,b'GGUFfixture'); config=layer(CONFIG,b'{}')
    m={'schemaVersion':2,'mediaType':MEDIA,'config':config,'layers':[model]}
    return blobs,m,tmp_path/'manifest'


def write(m,p):
    raw=json.dumps(m).encode(); p.write_bytes(raw); return hashlib.sha256(raw).hexdigest()


def audit(b,m,p):
    return audit_store(p,b,write(m,p),m['layers'][0]['digest'][7:])


def test_store(tmp_path):
    b,m,p=fixture(tmp_path); files=audit(b,m,p)
    assert len(files)==3; check_unchanged(files)


@pytest.mark.parametrize('fault',['digest','size','extra_model','adapter','missing','tamper','symlink'])
def test_store_reject(tmp_path,fault):
    b,m,p=fixture(tmp_path); layer=m['layers'][0]; d=layer['digest'][7:]; blob=b/('sha256-'+d)
    if fault=='digest':
        write(m,p)
        with pytest.raises(ValueError): audit_store(p,b,'0'*64,d)
        return
    if fault=='size': layer['size']+=1
    if fault=='extra_model': m['layers'].append(dict(layer))
    if fault=='adapter': m['layers'].append({**layer,'mediaType':'application/vnd.ollama.image.adapter'})
    if fault=='missing': blob.unlink()
    if fault=='tamper': blob.write_bytes(b'GGUFchanged')
    if fault=='symlink':
        blob.unlink(); target=tmp_path/'other'; target.write_bytes(b'GGUFfixture'); blob.symlink_to(target)
    with pytest.raises((OSError,ValueError)): audit(b,m,p)


def test_mutation(tmp_path):
    b,m,p=fixture(tmp_path); files=audit(b,m,p); p.write_text('{}')
    with pytest.raises(ValueError): check_unchanged(files)


def test_connection(approved,tmp_path):
    b,m,p=fixture(tmp_path); digest=write(m,p); gguf=m['layers'][0]['digest'][7:]
    provenance={'archive_sha256':'b'*64,'server_sha256':digest,'gguf_sha256':gguf,
                'converter_sha256':'c'*64,'tokenizer_sha256':'d'*64}
    key=b'k'*32; tag=hmac.new(key,provenance_message(provenance),hashlib.sha256).hexdigest()
    calls=[]
    def send(path,payload=None):
        calls.append(path)
        if path=='/api/tags': return {'models':[{'name':'logos:v2','digest':digest,'details':{'format':'gguf'}}]}
        request=json.loads(payload['prompt'])
        return {'model':'logos:v2','done':True,'done_reason':'stop','eval_count':12,
                'response':json.dumps({'role':request['role'],'base_sha256':request['base_sha256'],'notes':'plan','edits':[]})}
    backend=StoreNeuralBackend('archive','logos:v2',digest,manifest_path=p,blob_dir=b,manifest=provenance,
        gguf_path=b/('sha256-'+gguf),conversion_tag=tag,conversion_key=key,allow_inference=True,send=send)
    assert backend.step(session())['accepted'] and backend.status()['offline_store_verified']
    assert not backend.status()['service_weight_binding_verified']
    p.write_text('{}')
    with pytest.raises(ValueError): backend.step(session())
    assert calls.count('/api/generate')==1


def test_measured_probe():
    report=probe()
    assert not report['sandbox_qualified'] and not report['candidate_executed']
    assert set(report['namespace_separation']) in (set(),set(NAMESPACES))
    assert type(report['private_proc_mount']) is bool
