import hashlib
import hmac
import pytest
from logos_code_reasoning import assess, signing_message

KEY = b'k'*32


def plan():
    return {'problem':'a'*64, 'hypotheses':['A','B','C'], 'checks':[
        {'id':'setup','cost':1,'depends':[],'predictions':{'A':True,'B':True,'C':True}},
        {'id':'cheap','cost':2,'depends':['setup'],'predictions':{'A':True,'B':False,'C':False}},
        {'id':'expensive','cost':6,'depends':[],'predictions':{'A':False,'B':True,'C':False}},
    ]}


def obs(ident, outcome):
    return {'id':ident,'outcome':outcome,'evidence':'e'*64}


def sign(p, rows):
    return hmac.new(KEY, signing_message(p, rows), hashlib.sha256).hexdigest()


def run(rows=(), budget=10, p=None):
    p = plan() if p is None else p
    rows = list(rows)
    return assess(p, rows, sign(p, rows), KEY, budget=budget)


def test_prerequisite_selection():
    r=run(); assert (r['next_check'],r['target_check'],r['planned_cost'])==('setup','cheap',3)
    assert not r['hypothesis_proven'] and not r['execution_authorized']


def test_discrimination():
    r=run([obs('setup',True)]); assert r['next_check']=='cheap' and r['spent']==1
    r=run([obs('setup',True),obs('cheap',True)])
    assert r['remaining']==['A'] and r['status']=='one_consistent_hypothesis' and not r['hypothesis_proven']


def test_reject_all():
    r=run([obs('setup',False)]); assert r['status']=='all_hypotheses_rejected' and not r['remaining']


def test_inconclusive():
    r=run([obs('setup',None)]); assert r['remaining']==['A','B','C'] and r['next_check']=='expensive'


def test_budget():
    assert run(budget=2)['status']=='underdetermined'
    with pytest.raises(ValueError): run([obs('expensive',True)],budget=2)


def test_missing_dependency():
    with pytest.raises(ValueError): run([obs('cheap',True)])
    with pytest.raises(ValueError): run([obs('setup',None),obs('cheap',True)])


def test_duplicate():
    with pytest.raises(ValueError): run([obs('setup',True),obs('setup',True)])


def test_authentication():
    p=plan(); rows=[obs('setup',True)]; tag=sign(p,rows); rows[0]['outcome']=False
    with pytest.raises(ValueError): assess(p,rows,tag,KEY,budget=10)


def test_wrong_plan():
    p=plan(); tag=sign(p,[]); p['problem']='b'*64
    with pytest.raises(ValueError): assess(p,[],tag,KEY,budget=10)


@pytest.mark.parametrize('fault',['future','cost','prediction','duplicate','hypothesis'])
def test_invalid_plan(fault):
    p=plan()
    if fault=='future': p['checks'][0]['depends']=['cheap']
    if fault=='cost': p['checks'][0]['cost']=True
    if fault=='prediction': p['checks'][0]['predictions']['A']=1
    if fault=='duplicate': p['checks'][1]['id']='setup'
    if fault=='hypothesis': p['hypotheses']=['A','A']
    with pytest.raises(ValueError): run(p=p)


def test_no_discrimination():
    p=plan(); p['checks']=p['checks'][:1]
    assert run(p=p)['status']=='underdetermined'
