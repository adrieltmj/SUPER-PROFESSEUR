import pytest
from fractions import Fraction as F
from athena_science_labs import LABS, run, coverage
from logos_code_execution_policy import sha


def test_coverage():
    assert len(coverage()['laboratories'])==6
    assert not coverage()['mastery_certified']


@pytest.mark.parametrize('subject', sorted(LABS))
def test_reproducible(subject):
    for n in range(2,33):
        r=run(subject,n)
        assert r==run(subject,n)
        assert r['sha256']==sha({k:v for k,v in r.items() if k!='sha256'})
        assert not r['physical_experiment'] and not r['mastery_certified']


def test_induction():
    r=run('mathematics',10)
    assert r['result']['all_equal'] and r['rows'][-1]['sum']=='55'
    assert 'récurrence' in r['result']['proof']


def test_euler():
    r=run('physics',10)
    assert r['rows'][-1]=={'t_s':'1','euler_m':'9/2','exact_m':'5'}
    assert F(run('physics',20)['result']['error_m'])==F(1,4)


def test_chemistry():
    r=run('chemistry',7)
    assert r['rows']==[{'species':'H2','before':7,'after':1},
                       {'species':'O2','before':4,'after':1},
                       {'species':'H2O','before':0,'after':6}]
    assert r['result']['hydrogen_conserved'] and r['result']['oxygen_conserved']


def test_mendel():
    r=run('biology',8)
    assert [x['probability'] for x in r['rows']]==['1/4','1/2','1/4']
    assert r['result']['expected_recessive']=='2'


def test_flux():
    r=run('astronomy',4)
    assert [x['relative_flux'] for x in r['rows']]==['1','1/4','1/9','1/16']


def test_binomial():
    r=run('statistics',3)
    assert [x['probability'] for x in r['rows']]==['1/8','3/8','3/8','1/8']
    assert r['result']=={'probability_sum':'1','expected_successes':'3/2','variance':'3/4'}


@pytest.mark.parametrize('n',[True,1,33,2.5,'4'])
def test_bounds(n):
    with pytest.raises(ValueError): run('physics',n)


def test_unknown():
    with pytest.raises(ValueError): run('medicine',4)
