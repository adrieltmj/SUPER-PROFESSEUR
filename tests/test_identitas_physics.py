import pytest
from super_professeur.identitas_physics import oscillator_cycle
from super_professeur.scientific_learning import LearningJournal
from super_professeur.veritas_supreme import digest


def test_cycle():
    r=oscillator_cycle([1,2,3],[4,5],steps=120)
    assert r['model']['training_candidates']==[{'powers':[2],'scale':'1/2'}]
    assert r['status']=='consistent_synthetic_model'
    assert r['claim']['status']=='awaiting_review'
    assert r['numerical_resolution_adequate']


def test_underresolved():
    r=oscillator_cycle([1,2,3],[4,5],duration=5,steps=20,tolerance='0')
    assert r['status']=='inconclusive_numeric_resolution'
    assert r['claim']['evidence'][0]['outcome']=='inconclusive'


def test_holdout_does_not_fit():
    a=oscillator_cycle([1,2,3],[4,5]); b=oscillator_cycle([1,2,3],[6,7])
    assert a['model']['candidate_sha256']==b['model']['candidate_sha256']


def test_replay():
    r=oscillator_cycle([1,2,3],[4,5]); assert LearningJournal(r['journal']).export()==r['journal']
    assert r['report_sha256']==digest({k:v for k,v in r.items() if k!='report_sha256'})
    assert r==oscillator_cycle([1,2,3],[4,5])


def test_scope():
    r=oscillator_cycle([1,2,3],[4,5]); assert r['simulation_only']
    assert not any(r[k] for k in ('empirical_validation','external_review','novelty_verified','training_authorized','network_authorized'))


@pytest.mark.parametrize('a,b', [([1,2],[3,4]),([1,2,3],[4]),([1,2,3],[3,4]),([1,True,3],[4,5]),([0,2,3],[4,5]),([1,2,3],[4,101])])
def test_invalid_amplitudes(a,b):
    with pytest.raises(ValueError): oscillator_cycle(a,b)


@pytest.mark.parametrize('kw',[{'steps':1001},{'steps':True},{'tolerance':'-1'},{'tolerance':'2'},{'duration':100}])
def test_bounds(kw):
    with pytest.raises(ValueError): oscillator_cycle([1,2,3],[4,5],**kw)
