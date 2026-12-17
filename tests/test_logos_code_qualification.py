import pytest
from logos_code_qualification import assess, wilson


def fixture(n=100):
    m={f'{d}{i}':d for d in ('code','science') for i in range(n)}
    def rows(new):
        return [{'task_id':k,'passed': (new or int(k[4:])<n//2) if v=='code' else True,'evidence_sha256':'a'*64} for k,v in m.items()]
    return m, rows(False), rows(True)


def test_good():
    r=assess(*fixture())
    assert r['numeric_pilot_gate'] and not r['qualified'] and not r['promoted']
    assert r['domains']['code']['improved']==50


def test_small():
    assert not assess(*fixture(10))['numeric_pilot_gate']


def test_regression():
    m,a,b=fixture(); b[-1]['passed']=False
    assert not assess(m,a,b)['numeric_pilot_gate']


def test_no_gain():
    m,a,b=fixture(); assert not assess(m,a,a)['numeric_pilot_gate']


@pytest.mark.parametrize('fault',['missing','duplicate','unknown','nonbool','hash','schema'])
def test_bad(fault):
    m,a,b=fixture(3)
    if fault=='missing': b.pop()
    if fault=='duplicate': b.append(b[0])
    if fault=='unknown': b[0]['task_id']='unknown'
    if fault=='nonbool': b[0]['passed']=1
    if fault=='hash': b[0]['evidence_sha256']='bad'
    if fault=='schema': b[0]['extra']=1
    with pytest.raises(ValueError): assess(m,a,b)


def test_missing_domain():
    m={'a':'code'}; row=[{'task_id':'a','passed':True,'evidence_sha256':'a'*64}]
    with pytest.raises(ValueError): assess(m,row,row)


def test_interval():
    lo,hi=wilson(80,100); assert 0<lo<.8<hi<1
