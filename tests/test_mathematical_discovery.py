from fractions import Fraction
import pytest
from super_professeur.mathematical_discovery import discover, evaluate, digest


@pytest.mark.parametrize('degree', range(9))
def test_polynomial(degree):
    values = [str(sum(Fraction(j+1, j+2)*n**j for j in range(degree+1))) for n in range(15)]
    r = discover(values[:12],values[12:])
    assert r['status']=='consistent_with_reserved_samples'
    assert r['candidate']['degree']==degree
    assert not r['universal_proof'] and not r['novelty_verified']
    assert r['candidate_sha256']==digest(r['candidate'])


def test_squares():
    r=discover(['0','1','4','9'],['16','25'])
    assert r['candidate']['coefficients']==['0','1','2']
    assert evaluate([Fraction(v) for v in r['candidate']['coefficients']],10)==100


def test_counterexample_and_no_refit():
    train=['0','1','4','9']; good=discover(train,['16','25']); bad=discover(train,['17','25'])
    assert good['candidate_sha256']==bad['candidate_sha256']
    assert bad['status']=='counterexample_found'
    assert bad['counterexamples']==[dict(index=4,predicted='16',observed='17',matches=False)]


def test_no_candidate():
    assert discover(['1','2','4','8','16'],['32','64'],max_degree=2)['status']=='no_candidate'


@pytest.mark.parametrize('training,reserved,degree', [(['1']*3,['1']*2,8),(['1']*4,['1'],8),(['1']*63,['1']*2,8),(['1']*4,['1']*2,9),(['1']*4,['1']*2,True),(['1/0']*4,['1']*2,8),(['1']*4,['NaN','1'],8)])
def test_invalid(training,reserved,degree):
    with pytest.raises(ValueError): discover(training,reserved,degree)


def test_no_universal_claim():
    r=discover(['0']*4,['0']*2)
    assert not r['universal_proof'] and not r['training_authorized']


@pytest.mark.parametrize('index',[-1,1000001,True])
def test_index(index):
    with pytest.raises(ValueError): evaluate([Fraction(1)],index)
