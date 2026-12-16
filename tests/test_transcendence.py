import pytest
from super_professeur.transcendence import build_lesson, reproduce, grade
from super_professeur.veritas_supreme import digest


def t(p,c='1'): return dict(powers=p,coefficient=c)


@pytest.mark.parametrize('language',['fr','en'])
def test_proof(language):
    r=build_lesson([t([1],'1/2'),t([1],'1/2')],[t([1])],1,language)
    assert r['status']=='proved' and r['verification']['claim_verified']
    assert reproduce(r) and len(r['steps'])==3
    assert not r['external_review'] and not r['automatic_publication'] and not r['training_authorized']


def test_refutation():
    r=build_lesson([t([1,1])],[],2)
    assert r['status']=='refuted' and r['counterexample']['point']==[1,1]
    assert r['answer_key']==dict(left='4',right='0')


def test_grade():
    r=build_lesson([t([1],'1/3')],[t([1],'1/3')],1)
    assert grade(r,'-4/6','0')==dict(left_correct=True,right_correct=False)


@pytest.mark.parametrize('field',['steps','answer_key','status','lesson_sha256','verification'])
def test_tamper(field):
    r=build_lesson([],[],1); r[field]='changed'
    assert not reproduce(r)
    with pytest.raises(ValueError): grade(r,'0','0')


def test_hash():
    r=build_lesson([],[],3)
    assert r['lesson_sha256']==digest({k:v for k,v in r.items() if k!='lesson_sha256'})


def test_no_alias():
    a=[t([1])]; r=build_lesson(a,a,1); a[0]['coefficient']='2'
    assert reproduce(r)


@pytest.mark.parametrize('n,lang',[(0,'fr'),(True,'fr'),(4,'en'),(1,'es')])
def test_invalid(n,lang):
    with pytest.raises(ValueError): build_lesson([],[],n,lang)


@pytest.mark.parametrize('answer',['NaN','1/0','x','1'*1401])
def test_invalid_answer(answer):
    with pytest.raises(ValueError): grade(build_lesson([],[],1),answer,'0')


def test_budget():
    primes=[n for n in range(2,600) if all(n%d for d in range(2,int(n**0.5)+1))]
    with pytest.raises(ValueError,match='resource bound'):
        build_lesson([t([0],f'1/{p**10}') for p in primes],[],1)
