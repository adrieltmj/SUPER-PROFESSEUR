import json
import pytest
import logos_supreme_neural as neural
from test_logos_supreme_integration import session

MODEL, DIGEST = 'logos:v2', 'a'*64


@pytest.fixture
def approved(monkeypatch):
    monkeypatch.setattr(neural, 'verify', lambda path: {'archive_sha256': 'b'*64})


def server(fault=None):
    calls=[]
    def send(path, payload=None):
        calls.append(path)
        if path == '/api/tags':
            return {'models': [{'name': MODEL, 'digest': 'c'*64 if fault=='digest' or (fault=='changed' and len(calls)>1) else DIGEST,
                               'details': {'format': 'gguf'}}]}
        p=json.loads(payload['prompt'])
        assert payload['keep_alive']==0 and payload['stream'] is False
        assert payload['options']['num_predict']==16
        return {'model': MODEL, 'done': True, 'done_reason': 'length' if fault=='truncated' else 'stop',
                'eval_count': 17 if fault=='tokens' else 12,
                'response': json.dumps({'role':p['role'],'base_sha256':p['base_sha256'],'notes':'plan','edits':[]})}
    return send,calls


def backend(send, **kwargs):
    return neural.LocalNeuralBackend('archive.tar.gz',MODEL,DIGEST,allow_inference=True,
                                     output_tokens=16,total_tokens=32,send=send,**kwargs)


def test_real_archive_required(tmp_path):
    with pytest.raises(FileNotFoundError): neural.LocalNeuralBackend(tmp_path/'missing',MODEL,DIGEST,allow_inference=True)


def test_approval():
    with pytest.raises(PermissionError): neural.LocalNeuralBackend('missing',MODEL,DIGEST)


def test_integrated(approved):
    send,calls=server(); b=backend(send); s=session()
    assert b.step(s)['accepted'] and s.status()['stage']=='CODER'
    assert calls==['/api/tags','/api/generate','/api/tags']
    assert b.status()['reserved_output_tokens']==16 and not b.status()['weight_equivalence_verified']


@pytest.mark.parametrize('fault',['digest','changed','truncated','tokens'])
def test_fail_closed(approved,fault):
    send,calls=server(fault); b=backend(send); s=session()
    with pytest.raises(ValueError): b.step(s)
    assert s.status()['stage']=='ARCHITECT'
    assert b.status()['reserved_output_tokens']==(0 if fault=='digest' else 16)


def test_budget(approved):
    send,calls=server(); b=backend(send)
    b.step(session()); b.step(session())
    with pytest.raises(ValueError): b.step(session())
    assert calls.count('/api/generate')==2


def test_reject_cloud(approved):
    with pytest.raises(ValueError): neural.LocalNeuralBackend('x','logos:cloud',DIGEST,allow_inference=True)


def test_calibration_scope(approved):
    from test_logos_supreme_metacognition import configure
    s=session(); configure(s)
    b=neural.LocalNeuralBackend('x',MODEL,'c'*64,allow_inference=True,send=server()[0])
    with pytest.raises(ValueError): b.step(s)
    assert b.status()['calls']==0
