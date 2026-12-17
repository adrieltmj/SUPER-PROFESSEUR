import hashlib
import pytest
from super_professeur.logos_campaign import *
from super_professeur.logos_supreme import grade


def test_seed():
    rows=seed_corpus(); r=campaign_status()
    assert len(rows)==240 and r['train_rows']==192 and r['dev_rows']==48
    assert r['holdout_rows']==0 and not r['qualified']
    assert len({x['group'] for x in rows})==120
    assert audit_corpus(rows)['sha256']==audit_corpus(seed_corpus())['sha256']
    dev={x['id']:x['answer'] for x in rows if x['split']=='dev'}
    assert grade(rows,'dev',dev,'a'*64)['correct']==48


class Tokenizer:
    def apply_chat_template(self,messages,tokenize,add_generation_prompt):
        return [1,2] if len(messages)==1 else [1,2,3,4]
    def decode(self,ids,skip_special_tokens):
        return ','.join(map(str,ids))


def test_chat_template():
    assert encode_chat(Tokenizer(),'q','a')==([1,2],[3,4])
    class Broken(Tokenizer):
        def apply_chat_template(self,messages,**kwargs): return [1,2] if len(messages)==1 else [9,3]
    with pytest.raises(ValueError): encode_chat(Broken(),'q','a')


def test_local_loader_guards(tmp_path):
    with pytest.raises(PermissionError): load_local(tmp_path,{})
    p=tmp_path/'config.json'; p.write_text('{}')
    manifest={p.name:hashlib.sha256(p.read_bytes()).hexdigest()}
    with pytest.raises(ValueError,match='Safetensors'): load_local(tmp_path,manifest,authorized=True)
    q=tmp_path/'model.safetensors'; q.write_bytes(b'test'); manifest[q.name]=hashlib.sha256(q.read_bytes()).hexdigest()
    with pytest.raises(ValueError,match='budget'): load_local(tmp_path,manifest,authorized=True,max_snapshot_bytes=1)


def test_generation_boundary():
    torch=pytest.importorskip('torch')
    class Model:
        def generate(self,**kw):
            assert not kw['do_sample']; return torch.cat([kw['input_ids'],torch.tensor([[3,4]])],dim=1)
    assert infer_chat(Model(),Tokenizer(),'q')=='3,4'
    with pytest.raises(ValueError): infer_chat(Model(),Tokenizer(),'q',1)
    with pytest.raises(ValueError): infer_chat(Model(),Tokenizer(),'q',0)


def test_training_lock():
    with pytest.raises(PermissionError): local_training(None,None,[],[])


@pytest.mark.parametrize('p,o,t,ok',[([1,2],[1,2],0,True),([1,2],[1,3],.5,False),([1,2],[1,3],1,True)])
def test_hypothesis(p,o,t,ok):
    r=check_hypothesis(p,o,t); assert r['consistent']==ok and not r['discovery_proven']


@pytest.mark.parametrize('p,o,t',[([],[],0),([1],[1,2],0),([float('nan')],[1],0),([1],[1],-1),([1e308],[-1e308],0)])
def test_invalid_hypothesis(p,o,t):
    with pytest.raises(ValueError): check_hypothesis(p,o,t)


def test_seed_cli(tmp_path):
    p=tmp_path/'seed.json';main(['seed','--output',str(p)])
    assert len(json.loads(p.read_text()))==240
    with pytest.raises(FileExistsError):main(['seed','--output',str(p)])


def test_diagnostic_cli_no_approval(tmp_path):
    with pytest.raises(SystemExit):
        main(['diagnostic','--snapshot',str(tmp_path),'--manifest',str(tmp_path/'m.json'),'--output',str(tmp_path/'report.json'),'--max-snapshot-bytes','100'])
    assert not (tmp_path/'report.json').exists()
