import pytest
from athena_fundamental_sciences import LESSONS, lesson, exercise, grade, coverage, _exercise


def test_coverage():
    c = coverage()
    assert len(c['introductory_lessons']) == 12 and c['family_targets'] == 36
    assert len({t.split(':')[0] for t in c['introductory_lessons']}) == 6
    assert not c['expertise_certified']


@pytest.mark.parametrize('target', sorted(LESSONS))
def test_exercises(target):
    for seed in range(30):
        p, answer, item = _exercise(target, seed)
        assert p == exercise(target, seed) and 'answer' not in p
        assert item == lesson(target)
        r = grade(target, seed, p['id'], answer)
        assert r['passed'] and not r['mastery_certified']
        assert not grade(target, seed, p['id'], '0' if not p['options'] else 'wrong')['passed']


def test_known_genetics():
    p = exercise('biology:2', 1)
    assert grade('biology:2', 1, p['id'], '0,25')['passed']
    assert not grade('biology:2', 1, p['id'], '1/2')['passed']


def test_known_statistics():
    p, a, _ = _exercise('statistics:1', 2)
    assert p['question'] == 'Calcule la moyenne des observations 3, 4, 4.'
    assert a == '11/3'


def test_id_binding():
    p = exercise('mathematics:1', 1)
    with pytest.raises(ValueError): grade('mathematics:1', 2, p['id'], '2')


@pytest.mark.parametrize('bad',['1/0','nan','1e4','1 + 2','9'*40])
def test_numeric_rejection(bad):
    p = exercise('mathematics:1', 1)
    with pytest.raises(ValueError): grade('mathematics:1', 1, p['id'], bad)


def test_invalid_seed_and_target():
    with pytest.raises(ValueError): exercise('mathematics:1', True)
    with pytest.raises(ValueError): lesson('medicine:1')
