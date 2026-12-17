import pytest
from athena_technology_advanced import ADVANCED, lesson, exercise, grade, coverage


@pytest.mark.parametrize('target,answer',[
    ('computing:3','7'),('computing:4','Les cas testés réussissent'),('computing:5','3'),
    ('computing:6','Entrées communes et mesures répétées'),('ai:3','2/5'),('ai:4','1/2'),
    ('ai:5','12'),('ai:6','Ne pas utiliser le test pour régler le modèle'),('robotics:3','5/2'),
    ('robotics:4','6'),('robotics:5','Suspendre le mouvement et réévaluer'),
    ('robotics:6','Mêmes scénarios et échecs documentés'),('electronics:3','6'),('electronics:4','4'),
    ('electronics:5','6'),('electronics:6','5'),('telecommunications:3','4'),('telecommunications:4','2/5'),
    ('telecommunications:5','1/4'),('telecommunications:6','Charge comparable et mesures répétées'),
    ('cybersecurity:3','Refuser'),('cybersecurity:4','2/5'),('cybersecurity:5','Lecture seule'),
    ('cybersecurity:6','Autorisation explicite et périmètre défini'),
])
def test_reference(target,answer):
    p=exercise(target,2)
    assert grade(target,2,p['id'],answer,p['unit'])['passed']
    assert not grade(target,2,p['id'],answer,'wrong')['passed']
    assert 'answer' not in p and not lesson(target)['independent_reviewed']


@pytest.mark.parametrize('target',sorted(ADVANCED))
def test_generation(target):
    for seed in range(30):
        p=exercise(target,seed)
        assert p==exercise(target,seed)
        answer=grade(target,seed,p['id'],p['options'][0] if p['options'] else '0',p['unit'])['answer']
        assert grade(target,seed,p['id'],answer,p['unit'])['passed']


def test_coverage():
    assert set(coverage()['targets_with_example'])=={f'{s}:{i}' for s in ('computing','ai','robotics','electronics','telecommunications','cybersecurity') for i in range(3,7)}
    assert not coverage()['mastery_certified']


@pytest.mark.parametrize('seed',[-1,True,2**32,'2'])
def test_seed(seed):
    with pytest.raises(ValueError): exercise('computing:3',seed)


@pytest.mark.parametrize('response',['1/0','1e5','9'*100,''])
def test_bad_response(response):
    p=exercise('computing:3',2)
    with pytest.raises(ValueError): grade('computing:3',2,p['id'],response,p['unit'])


def test_scope():
    with pytest.raises(ValueError): lesson('physics:3')
    with pytest.raises(ValueError): grade('computing:3',2,'other','7','nœuds')
    p=exercise('ai:6',2)
    with pytest.raises(ValueError): grade('ai:6',2,p['id'],'unknown','')
