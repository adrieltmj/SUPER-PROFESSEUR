import pytest
from super_professeur import sapiens_symbolic as s


@pytest.mark.parametrize('operation,left,right,bad', [
    ('add',['1'],['2'],['3','1']),
    ('multiply',['1','1'],['1','-1'],['1','2','-4','1']),
    ('add',['1'],['-1'],[]),
])
def test_cross_check_rejects_invalid_output_shape(monkeypatch,operation,left,right,bad):
    original=s.encode
    calls=0
    def encode(p):
        nonlocal calls
        calls+=1
        return bad if calls==1 else original(p)
    monkeypatch.setattr(s,'encode',encode)
    with pytest.raises(RuntimeError,match='cross-check'):
        s.transform(operation,left,right)


def test_replayable_proof():
    initial=['2','6','14']
    steps=[{'operation':'add_both','value':'-6','state':['2','0','8']},
           {'operation':'divide_both','value':'2','state':['1','0','4']}]
    r=s.linear_proof(initial,steps)
    assert r['verified'] and r['solution']=='4'
    assert r['steps'][0]['before']==initial
    replay=[{k:t[k] for k in ('operation','value','state')} for t in r['steps']]
    assert s.linear_proof(initial,replay)==r


def test_failed_proof_preserves_submitted_state():
    r=s.linear_proof(['2','6','14'],[{'operation':'add_both','value':'-6','state':['2','0','9']}])
    assert not r['verified'] and r['steps'][0]['state']==['2','0','9']
    assert r['steps'][0]['expected']==['2','0','8']


@pytest.mark.parametrize('op',['multiply_both','divide_both'])
def test_zero_not_reversible(op):
    with pytest.raises(ValueError): s.linear_proof(['2','6','14'],[{'operation':op,'value':'0','state':['0','0','0']}])


@pytest.mark.parametrize('op,left,right,expected',[
    ('add',['1/2','1'],['1/3','-1'],['5/6']),
    ('multiply',['1','1'],['1','-1'],['1','0','-1']),
    ('derivative',['3','2','1/2'],None,['2','1']),
    ('derivative',['5'],None,['0']),
])
def test_exact_transform(op,left,right,expected):
    r=s.transform(op,left,right)
    assert r['coefficients']==expected and r['verified']


@pytest.mark.parametrize('args,kind,roots',[
    (('1','-5','6'),'two_rational_roots',['2','3']),
    (('1','-2','1'),'double_root',['1']),
    (('1','0','1'),'no_real_roots',None),
    (('1','0','-2'),'two_irrational_real_roots',None),
])
def test_quadratic(args,kind,roots):
    r=s.quadratic(*args)
    assert r['kind']==kind and r['verified'] and r.get('roots')==roots
    if kind=='two_irrational_real_roots': assert (r['center'],r['radius_squared'])==('0','2')


def test_identity_counterexample():
    r=s.polynomial_identity(['0','1'],['0','2'])
    assert r['verified'] and not r['identical'] and r['counterexample']=={'x':1,'left':'1','right':'2'}
