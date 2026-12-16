import pytest
from fractions import Fraction
from super_professeur.theorema import parse, verify_identity, discover_binomial, evaluate


def term(p,c='1'): return dict(powers=p,coefficient=c)


@pytest.mark.parametrize('degree',range(9))
def test_binomial(degree):
    r=discover_binomial(degree)
    assert r['verification']['status']=='proved'
    assert len(r['expansion'])==degree+1
    assert not r['verification']['novelty_verified']


def test_normalization():
    r=verify_identity([term([2],'1/2'),term([2],'1/2'),term([0],'0')],[term([2])],1)
    assert r['status']=='proved' and not r['residual']


def test_refute():
    r=verify_identity([term([2,0]),term([0,2])],[term([2,0]),term([1,1],'2'),term([0,2])],2)
    assert r['status']=='refuted' and r['counterexample']==dict(point=[1,1],left='2',right='4')


def test_grid_not_just_zero_one():
    r=verify_identity([term([2]),term([1],'-1')],[],1)
    assert r['counterexample']['point']==[2]


def test_three_variables():
    r=verify_identity([term([1,1,1],'2')],[term([1,1,1],'3')],3)
    assert r['counterexample']['point']==[1,1,1]


@pytest.mark.parametrize('terms,n', [([term([9])],1),([term([True])],1),([term([1],'1/0')],1),([term([1],'nan')],1),([term([1,1])],1),([],4),([],True),([term([5,4])],2)])
def test_invalid(terms,n):
    with pytest.raises(ValueError): parse(terms,n)


def test_zero():
    assert verify_identity([],[],3)['status']=='proved'


def test_exact_evaluation():
    assert evaluate(parse([term([1],'1/3')],1),[2])==Fraction(2,3)


@pytest.mark.parametrize('degree',[-1,9,True])
def test_invalid_degree(degree):
    with pytest.raises(ValueError): discover_binomial(degree)
