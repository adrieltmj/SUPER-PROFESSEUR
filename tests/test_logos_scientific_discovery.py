import pytest
from logos_scientific_discovery import discover

L = (1,0,0,0,0,0,0)
T = (0,0,1,0,0,0,0)
V = (1,0,-1,0,0,0,0)
Z = (0,)*7


def row(x,y,t=0):
    return {'x': x, 'y': y, 'tolerance': t}


def train():
    return [row([6,2],3), row([12,3],4), row([20,4],5)]


def hold():
    return [row([30,5],6), row([42,6],7)]


def run(a=None,b=None):
    return discover([L,T], V, train() if a is None else a, hold() if b is None else b)


def test_speed():
    r=run(); assert r['searched']==25 and len(r['candidates'])==1
    assert r['candidates'][0]['powers']==[1,-1]
    assert r['candidates'][0]['holdout_passed']==2
    assert not r['novelty_proven'] and not r['teaching_as_fact_authorized']


def test_counterexample():
    r=run(b=[row([30,5],8),row([42,6],7)])
    c=r['candidates'][0]; assert c['holdout_passed']==1 and c['counterexample']['predicted']=='6'


def test_tolerance():
    r=run(b=[row([30,5],'6.1','0.1'),row([42,6],7)])
    assert r['candidates'][0]['holdout_passed']==2


def test_dimension():
    assert discover([L,T], (0,1,0,0,0,0,0), train(), hold())['status']=='no_fit'


def test_overlap():
    with pytest.raises(ValueError): run(b=[train()[0],hold()[0]])


def test_ambiguity():
    a=[row([i,i],i) for i in (1,2,3)]
    b=[row([4,5],4),row([6,7],6)]
    r=discover([L,L], L,a,b)
    assert r['ambiguous_training_fit'] and len(r['candidates'])>1


@pytest.mark.parametrize('bad', [row([0,1],0),row([1,2],1,-1),row([1],1),row([True,2],1),row([1,2],1.0)])
def test_invalid(bad):
    with pytest.raises(ValueError): run(b=[bad,hold()[1]])


def test_inexact_training():
    a=train(); a[0]['tolerance']='1/10'
    with pytest.raises(ValueError): run(a=a)


def test_duplicate():
    with pytest.raises(ValueError): run(b=[hold()[0]]*2)


def test_rational():
    a=[row([i],str(i/2)) for i in (1,2,3)]
    r=discover([L],L,a,[row([4],2),row([5],'5/2')])
    assert r['candidates'][0]['coefficient']=='1/2'
