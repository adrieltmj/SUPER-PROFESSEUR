import pytest
from athena_adaptive_pedagogy import ScienceTutor, ALTERNATES
from athena_fundamental_advanced import coverage, grade
from athena_fundamental_sciences import _exercise as intro
from athena_fundamental_advanced import _exercise as advanced


def answer(target, seed):
    return (intro if int(target[-1]) <= 2 else advanced)(target, seed)[1]


@pytest.mark.parametrize('target', coverage()['targets_with_example'])
def test_all_targets(target):
    s = ScienceTutor(target, 2)
    p = s.status()['question']
    r = s.act('attempt', p['id'], answer(target, 2))
    assert r['phase'] == 'transfer' and r['question']['question'] != p['question']
    a = ALTERNATES[target][2] if target in ALTERNATES else answer(target, s._transfer_seed)
    r = s.act('attempt', r['question']['id'], a)
    assert r['phase'] == 'complete' and r['near_transfer_observed']
    assert not r['mastery_certified'] and not r['reasoning_verified']


def test_support_not_autonomy():
    s = ScienceTutor('physics:1', 2)
    q = s.status()['question']['id']
    s.act('skip', q)
    q = s.status()['question']['id']
    s.act('hint', q)
    r = s.act('attempt', q, answer('physics:1', s._transfer_seed))
    assert r['results']['transfer'] == 'correct_after_support_or_retry'
    assert not r['near_transfer_observed']


def test_retry_limit():
    s = ScienceTutor('mathematics:1', 2)
    q = s.status()['question']['id']
    for _ in range(3):
        r = s.act('attempt', q, '0')
    assert r['results']['practice'] == 'not_demonstrated' and r['phase'] == 'transfer'
    assert 'answer' not in r and not r['near_transfer_observed']
    with pytest.raises(ValueError): s.act('attempt', q, '12')


def test_invalid_input_no_change():
    s = ScienceTutor('statistics:1', 2)
    before = s.status(); q = before['question']['id']
    with pytest.raises(ValueError): s.act('attempt', q, '1/0')
    with pytest.raises(ValueError): s.act('hint', q, '3')
    assert s.status() == before


def test_copy_and_end():
    s = ScienceTutor('biology:1', 2)
    p = s.status(); p['question']['options'].clear()
    assert s.status()['question']['options']
    s.act('skip', s.status()['question']['id'])
    q = s.status()['question']['id']
    s.act('skip', q)
    with pytest.raises(ValueError): s.act('hint', q)
    assert not s.status()['near_transfer_observed']
