import hashlib
import copy
import pytest
from super_professeur.logos_supreme import *


def corpus():
    return [dict(id=f'{s}-{d}-{l}',group=f'{s}-{d}-{l}',source=s,license='owned',language=l,domain=d,split=s,prompt=f'{s} {d} {l}',answer='3/2',kind='number') for s in SPLITS for d in DOMAINS for l in LANGUAGES]


def outputs(rows, split, value):
    return {r['id']:value for r in rows if r['split']==split}


def test_corpus_coverage():
    assert audit_corpus(corpus())['rows']==48


@pytest.mark.parametrize('mutation', ['duplicate','group','source','license','number'])
def test_reject_corpus(mutation):
    rows=corpus()
    if mutation=='duplicate': rows[1]['prompt']=rows[0]['prompt'].upper()
    elif mutation=='group': rows[-1]['group']=rows[0]['group']
    elif mutation=='source': rows[-1]['source']=rows[0]['source']
    elif mutation=='license': rows[0]['license']='unknown'
    else: rows[0]['answer']='1/0'
    with pytest.raises(ValueError): audit_corpus(rows)


@pytest.mark.parametrize('value,ok',[('1,5',True),('6/4',True),('1.50',True),('3/0',False),('1+0.5',False),('NaN',False)])
def test_numeric(value,ok):
    assert correct(corpus()[0],value)==ok


def test_selection_and_tie():
    rows=corpus(); a=outputs(rows,'dev','1'); b=outputs(rows,'dev','1.5')
    assert select(rows,{'a'*64:a,'b'*64:b})['selected']=='b'*64
    assert select(rows,{'a'*64:b,'b'*64:b})['selected'] is None
    a[next(iter(a))]='1.5'; b[next(iter(b))]='0'
    assert select(rows,{'a'*64:a,'b'*64:b})['selected'] is None


def test_holdout_and_protected_loss():
    rows=corpus(); a=outputs(rows,'holdout','0'); b=outputs(rows,'holdout','1.5')
    report=qualify(rows,'a'*64,a,'b'*64,b,min_per_cell=1)
    assert report['objective_gate_passed'] and not report['model_qualified']
    assert not qualify(rows,'a'*64,a,'b'*64,b)['objective_gate_passed']
    k=next(iter(a)); a[k]='1.5'; b[k]='0'
    assert qualify(rows,'a'*64,a,'b'*64,b,1)['protected_losses']==[k]
    b.pop(k)
    with pytest.raises(ValueError): grade(rows,'holdout',b,'b'*64)


def test_snapshot(tmp_path):
    p=tmp_path/'weights.safetensors'; p.write_bytes(b'fixture'); manifest={p.name:hashlib.sha256(b'fixture').hexdigest()}
    assert verify_snapshot(tmp_path,manifest)==digest(manifest)
    p.write_bytes(b'changed')
    with pytest.raises(ValueError):verify_snapshot(tmp_path,manifest)


def test_snapshot_symlink(tmp_path):
    p=tmp_path/'x'; p.symlink_to('/etc/passwd')
    with pytest.raises(ValueError):verify_snapshot(tmp_path,{'x':'0'*64})


def test_real_cpu_adapter(tmp_path):
    torch=pytest.importorskip('torch'); from torch import nn
    from safetensors.torch import save_file,load_file
    torch.manual_seed(11); torch.set_num_threads(1)
    class Tiny(nn.Module):
        def __init__(self): super().__init__(); self.emb=nn.Embedding(8,8);self.head=nn.Linear(8,8)
        def forward(self,x): return self.head(self.emb(x))
    model=Tiny(); before=copy.deepcopy(model.state_dict()); examples=[([1],[3]),([2],[4])]
    with pytest.raises(PermissionError):train_adapter(model,examples,['head'])
    adapter,report=train_adapter(model,examples,['head'],authorized=True,steps=80,rank=4,lr=.05,seconds=30)
    assert report['steps']==80 and report['losses'][-1]<report['losses'][1] and adapter['head.B'].abs().sum()>0
    assert all(torch.equal(v,before[k]) for k,v in model.state_dict().items())
    p=tmp_path/'adapter.safetensors';save_file(adapter,p); restored=load_file(p)
    assert all(torch.equal(v,restored[k]) for k,v in adapter.items())
    with torch.no_grad():
        x=model.emb(torch.tensor([[1],[2]])); prediction=(model.head(x)+torch.nn.functional.linear(torch.nn.functional.linear(x,restored['head.A']),restored['head.B'])).argmax(-1).flatten().tolist()
    assert prediction==[3,4]
    print('CPU synthetic: loss %.6f -> %.6f, frozen base unchanged, adapter reload predictions %s'%(report['losses'][1],report['losses'][-1],prediction))


def test_training_partition_and_holdout_lock():
    rows=corpus(); seen=[]
    examples,sha=prepare_training(rows,lambda q,a:(seen.append(q) or ([1],[2])))
    assert len(examples)==16 and all(q.startswith('train') for q in seen)
    assert sha==audit_corpus(rows)['sha256']
    with pytest.raises(PermissionError):diagnose(rows,'holdout',lambda _:pytest.fail('Holdout opened'),'a'*64)
    seen.clear();raw,report=diagnose(rows,'dev',lambda q:seen.append(q) or '1.5','a'*64)
    assert len(raw)==16 and report['correct']==16 and all(q.startswith('dev') for q in seen)


def test_adapter_binding_and_rollback():
    torch=pytest.importorskip('torch'); from torch import nn
    model=nn.Sequential(nn.Linear(3,4)); sha=model_fingerprint(model); x=torch.ones(1,3); old=model(x).detach().clone()
    a={'0.A':torch.ones(2,3),'0.B':torch.ones(4,2)}
    with applied_adapter(model,a,sha): assert torch.allclose(model(x),old+6)
    assert model_fingerprint(model)==sha and torch.equal(model(x),old)
    with pytest.raises(ValueError):
        with applied_adapter(model,a,'0'*64): pass
    a['0.B'][0,0]=float('nan')
    with pytest.raises(ValueError):
        with applied_adapter(model,a,sha): pass
    assert model_fingerprint(model)==sha


def test_state_buffer_identity():
    torch=pytest.importorskip('torch'); from torch import nn
    m=nn.BatchNorm1d(3); a=model_fingerprint(m);m.running_mean[0]=1
    assert model_fingerprint(m)!=a
