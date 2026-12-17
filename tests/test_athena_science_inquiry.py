from fractions import Fraction as F
import pytest
from athena_science_inquiry import Interval, measured, compare, study, CASES
from logos_code_execution_policy import sha


def test_interval_arithmetic():
    a,b=measured(3,1),measured(5,1)
    assert (a+b).export()==['6','10']
    assert (a-b).export()==['-4','0']
    assert (a*b).export()==['8','24']
    assert (a/b).export()==['1/3','1']
    assert (measured(-3,1)*b).export()==['-24','-8']


@pytest.mark.parametrize('a,b',[(0,1),(1,1),(-1,1)])
def test_zero_denominator(a,b):
    with pytest.raises(ValueError): measured(1,0)/measured(a,b)


@pytest.mark.parametrize('obs,verdict',[(measured(10,1),'compatible_within_bounds'),(measured(15,1),'incompatible_within_bounds'),(measured(12,1),'inconclusive')])
def test_compare(obs,verdict):
    r=compare(measured(10,0),obs,F(2))
    assert r['verdict']==verdict and not r['theory_proven']


@pytest.mark.parametrize('case,a,b,o,expected',[
    ('physics_statistics',(10,1),(2,0),(5000,100),['9/2','11/2']),
    ('chemistry_mathematics',(8,0),(4,0),(2000,0),['2','2']),
    ('biology_statistics',(20,1),(100,0),(200,10),['19/100','21/100']),
    ('astronomy_physics',(2,0),(1,0),(250,0),['1/4','1/4']),
])
def test_studies(case,a,b,o,expected):
    r=study(case,a,b,o,600)
    assert r['prediction']==expected and not r['physical_experiment'] and not r['mastery_certified']
    assert r==study(case,a,b,o,600)
    assert r['sha256']==sha({k:v for k,v in r.items() if k!='sha256'})


def test_coverage():
    assert len({d for _,ds,_,_ in CASES.values() for d in ds})==6


@pytest.mark.parametrize('case,a,b,o,t',[
    ('unknown',(1,0),(1,0),(1,0),1),
    ('physics_statistics',(1,0),(1,1),(1,0),1),
    ('biology_statistics',(5,0),(4,0),(1,0),1),
    ('biology_statistics',(1,0),(4,0),(1001,0),1),
    ('astronomy_physics',(2,0),(2,0),(1,0),1),
    ('chemistry_mathematics',(True,0),(1,0),(1,0),1),
    ('physics_statistics',(1,0),(1,0),(1,0),-1),
])
def test_invalid(case,a,b,o,t):
    with pytest.raises(ValueError): study(case,a,b,o,t)
