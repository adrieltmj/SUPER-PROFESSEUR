import pytest
from athena_fundamental_advanced import TOPICS, lesson, exercise, grade, coverage, _exercise


def test_coverage():
    r = coverage()
    assert len(r['targets_with_example']) == r['family_targets'] == 36
    assert len(TOPICS) == 24 and not r['expertise_certified']


@pytest.mark.parametrize('target', sorted(TOPICS))
def test_examples(target):
    for seed in range(30):
        p,a,item = _exercise(target,seed)
        assert p == exercise(target,seed) and 'answer' not in p and item == lesson(target)
        result = grade(target,seed,p['id'],a)
        assert result['passed'] and not result['mastery_certified']
        assert not grade(target,seed,p['id'],'999999')['passed']


@pytest.mark.parametrize('target,expected', [
    ('mathematics:3','24'), ('mathematics:4','4'), ('mathematics:5','4'), ('mathematics:6','0'),
    ('physics:3','12'), ('physics:4','-12'), ('physics:5','12'), ('physics:6','1'),
    ('chemistry:3','3/4'), ('chemistry:4','3/4'), ('chemistry:5','48'), ('chemistry:6','1'),
    ('biology:3','9/10000'), ('biology:4','3/4'), ('biology:5','7791/2500'), ('biology:6','-1'),
    ('astronomy:3','1/9'), ('astronomy:4','1000/3'), ('astronomy:5','210'), ('astronomy:6','-1'),
    ('statistics:3','1/4'), ('statistics:4','3/4'), ('statistics:5','99/25'), ('statistics:6','7/200'),
])
def test_fixed_reference(target,expected):
    # Seed 2 produces a=3,b=4,c=4. Explicit reference values, not the generator oracle.
    assert grade(target,2,exercise(target,2)['id'],expected)['passed']


def test_intro_compatibility():
    p=exercise('physics:1',2)
    assert grade('physics:1',2,p['id'],'3')['passed']


def test_reject_invalid():
    p=exercise('physics:4',2)
    with pytest.raises(ValueError): grade('physics:4',2,'bad','-12')
    with pytest.raises(ValueError): grade('physics:4',2,p['id'],'1/0')
    with pytest.raises(ValueError): exercise('physics:4',True)
