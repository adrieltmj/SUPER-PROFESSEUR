import pytest
from super_professeur.theorema import verify_identity, discover_binomial
from super_professeur.veritas_supreme import audit_identity, digest


def term(p,c='1'): return dict(powers=p,coefficient=c)


def claim(a,b,n):
    r=verify_identity(a,b,n)
    return {k:r[k] for k in ('status','counterexample')}


@pytest.mark.parametrize('degree',range(9))
def test_binomial(degree):
    p=discover_binomial(degree)['expansion']
    # Compare separately represented, split coefficients.
    q=p+p
    a=[dict(t,coefficient=str(int(t['coefficient'])*2)) for t in p]
    r=audit_identity(a,q,2,claim(a,q,2))
    assert r['claim_verified'] and r['actual_status']=='proved'


def test_counterexample():
    a=[term([2]),term([1],'-1')]; b=[]
    r=audit_identity(a,b,1,claim(a,b,1))
    assert r['claim_verified'] and r['counterexample']['point']==[2]


def test_forged_proof():
    r=audit_identity([term([1])],[],1,dict(status='proved',counterexample=None))
    assert not r['claim_verified'] and r['actual_status']=='refuted'


@pytest.mark.parametrize('w',[None,dict(point=[0],left='0',right='0'),dict(point=[1],left='9',right='0'),dict(point=[True],left='1',right='0')])
def test_forged_witness(w):
    assert not audit_identity([term([1])],[],1,dict(status='refuted',counterexample=w))['claim_verified']


def test_alternative_witness():
    r=audit_identity([term([1])],[],1,dict(status='refuted',counterexample=dict(point=[2],left='2',right='0')))
    assert r['claim_verified']


def test_exact_fraction():
    a=[term([1,1,1],'1/3'),term([1,1,1],'1/6')]; b=[term([1,1,1],'1/2')]
    assert audit_identity(a,b,3,claim(a,b,3))['claim_verified']


def test_receipt():
    r=audit_identity([],[],3,dict(status='proved',counterexample=None))
    assert r['report_sha256']==digest({k:v for k,v in r.items() if k!='report_sha256'})
    assert not r['external_review'] and not r['teaching_as_fact'] and not r['training_authorized']


@pytest.mark.parametrize('a,n', [([term([9])],1),([term([1],'1/0')],1),([term([True])],1),([],4),([],True)])
def test_invalid(a,n):
    with pytest.raises(ValueError): audit_identity(a,[],n,dict(status='proved',counterexample=None))


def test_denominator_budget():
    primes=[n for n in range(2,600) if all(n%d for d in range(2,int(n**0.5)+1))]
    terms=[term([0],f'1/{p**10}') for p in primes]
    with pytest.raises(ValueError,match='resource bound'):
        audit_identity(terms,[],1,dict(status='proved',counterexample=None))
