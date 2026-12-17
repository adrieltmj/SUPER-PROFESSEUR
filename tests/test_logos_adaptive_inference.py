import hashlib
import hmac
import json
import pytest
from logos_adaptive_inference import AdaptiveNeuralBackend
from logos_filesystem_probe import probe
from logos_supreme_hardening import provenance_message
from test_logos_advanced_runtime import fixture, write
from test_logos_supreme_integration import session
from test_logos_supreme_neural import approved


def make(tmp_path, *, ram=4*1024**3, tokens=3000, max_context=8192, actual=3000):
    blobs,m,p=fixture(tmp_path); digest=write(m,p); gguf=m['layers'][0]['digest'][7:]
    provenance={'archive_sha256':'b'*64,'server_sha256':digest,'gguf_sha256':gguf,
                'converter_sha256':'c'*64,'tokenizer_sha256':'d'*64}
    key=b'k'*32; tag=hmac.new(key,provenance_message(provenance),hashlib.sha256).hexdigest()
    calls=[]; resources={'available_ram_bytes':ram,'cpu_threads':4}
    def send(path,payload=None):
        if path=='/api/tags':
            return {'models':[{'name':'logos:v2','digest':digest,'details':{'format':'gguf'}}]}
        calls.append(payload)
        request=json.loads(payload['prompt'])
        return {'model':'logos:v2','done':True,'done_reason':'stop','eval_count':12,
                'prompt_eval_count':actual,
                'response':json.dumps({'role':request['role'],'base_sha256':request['base_sha256'],'notes':'plan','edits':[]})}
    b=AdaptiveNeuralBackend('archive','logos:v2',digest,manifest_path=p,blob_dir=blobs,manifest=provenance,
        gguf_path=blobs/('sha256-'+gguf),conversion_tag=tag,conversion_key=key,allow_inference=True,send=send,
        output_tokens=16,total_tokens=32,count_prompt=lambda *args:tokens,kv_bytes_per_token=256*1024,
        max_context=max_context,measure=lambda:dict(resources))
    return b,calls,resources


def test_adaptive_options(approved,tmp_path):
    b,calls,_=make(tmp_path); assert b.step(session())['accepted']
    assert calls[0]['options']==dict(num_ctx=3072,num_thread=4,num_gpu=0,num_predict=16)
    assert b.status()['resource_plan']['admitted_estimate'] and not b.status()['actual_memory_verified']


def test_memory_refusal(approved,tmp_path):
    b,calls,_=make(tmp_path,ram=1024**3)
    with pytest.raises(ValueError): b.step(session())
    assert not calls and b.status()['reserved_output_tokens']==0


def test_context_refusal(approved,tmp_path):
    b,calls,_=make(tmp_path,max_context=2048)
    with pytest.raises(ValueError): b.step(session())
    assert not calls


def test_remeasure(approved,tmp_path):
    b,calls,resources=make(tmp_path); b.step(session()); resources['available_ram_bytes']=1024**3
    with pytest.raises(ValueError): b.step(session())
    assert len(calls)==1 and b.status()['reserved_output_tokens']==16


@pytest.mark.parametrize('actual',[2999,3001,None,True])
def test_prompt_mismatch(approved,tmp_path,actual):
    b,calls,_=make(tmp_path,actual=actual); s=session()
    with pytest.raises(ValueError): b.step(s)
    assert len(calls)==1 and b.status()['reserved_output_tokens']==16 and s.status()['stage']=='ARCHITECT'


def test_probe_scoped():
    r=probe(); assert not r['candidate_executed'] and not r['sandbox_qualified']
    assert type(r['filesystem']['abi']) is int and r['sentinel_unchanged']
