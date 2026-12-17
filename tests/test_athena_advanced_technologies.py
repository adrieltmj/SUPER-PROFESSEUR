import pytest
from athena_advanced_technologies import LESSONS, lesson, exercise, grade, coverage


@pytest.mark.parametrize('target,answer',[
    ('computing:1','16'),('computing:2','2'),('ai:1','Classification'),('ai:2','2/5'),
    ('robotics:1','3/2'),('robotics:2','3'),('electronics:1','0'),('electronics:2','6'),
    ('telecommunications:1','6'),('telecommunications:2','2/3'),
    ('cybersecurity:1','Secrets distincts'),('cybersecurity:2','Lecture seule'),
])
def test_reference(target,answer):
    p=exercise(target,2)
    assert grade(target,2,p['id'],answer,p['unit'])['passed']
    assert not grade(target,2,p['id'],answer,'wrong')['passed']
    assert 'answer' not in p and not lesson(target)['independent_reviewed']


@pytest.mark.parametrize('target',sorted(LESSONS))
def test_generation(target):
    for seed in range(30):
        p=exercise(target,seed)
        assert p==exercise(target,seed)
        answer=grade(target,seed,p['id'],p['options'][0] if p['options'] else '0',p['unit'])['answer']
        assert grade(target,seed,p['id'],answer,p['unit'])['passed']


def test_coverage():
    c=coverage()
    assert c['family_targets']==36 and len(c['targets_with_example'])==12
    assert not c['mastery_certified']


@pytest.mark.parametrize('seed',[-1,True,2**32,'2'])
def test_seed(seed):
    with pytest.raises(ValueError): exercise('computing:1',seed)


@pytest.mark.parametrize('response',['1/0','1e5','9'*100,''])
def test_bad_response(response):
    p=exercise('computing:1',2)
    with pytest.raises(ValueError): grade('computing:1',2,p['id'],response,p['unit'])


def test_scope():
    with pytest.raises(ValueError): lesson('physics:1')
    with pytest.raises(ValueError): grade('computing:1',2,'other','16','bits')
    p=exercise('ai:1',2)
    with pytest.raises(ValueError): grade('ai:1',2,p['id'],'unknown','')
