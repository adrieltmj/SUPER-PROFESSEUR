from fractions import Fraction as F
import json
import pytest
import athena_advanced_technologies as intro
import athena_technology_advanced as advanced
import athena_technology_teaching as teaching
import athena_technology_labs as labs
from logos_code_execution_policy import sha


@pytest.mark.parametrize('target', sorted(set(intro.LESSONS) | set(advanced.ADVANCED)))
def test_facade_preserves_legacy(target):
    module = intro if target in intro.LESSONS else advanced
    assert teaching.lesson(target) == module.lesson(target)
    for seed in (0, 2, 13, 2**32-1):
        p = teaching.exercise(target, seed)
        assert p == module.exercise(target, seed)
        sample = p['options'][0] if p['options'] else '0'
        result = teaching.grade(target, seed, p['id'], sample, p['unit'])
        assert result == module.grade(target, seed, p['id'], sample, p['unit'])
        with pytest.raises(ValueError):
            teaching.grade(target, seed, 'bad-id', sample, p['unit'])


def test_coverage():
    assert teaching.coverage()['family_targets'] == 36
    assert teaching.coverage()['intro_targets'] == 12
    assert teaching.coverage()['advanced_targets'] == 24
    assert len(labs.coverage()['laboratories']) == 6
    assert not teaching.coverage()['mastery_certified']


@pytest.mark.parametrize('target', [None, [], 'physics:1', 'ai:0', 'ai:7'])
def test_invalid_target(target):
    with pytest.raises(ValueError):
        teaching.lesson(target)
    with pytest.raises(ValueError):
        teaching.exercise(target, 0)
    with pytest.raises(ValueError):
        teaching.grade(target, 0, 'id', '0', '')


@pytest.mark.parametrize('subject', sorted(labs.LABS))
@pytest.mark.parametrize('n', [2, 3, 16, 31, 32])
def test_report(subject, n):
    report = labs.run(subject, n)
    assert report == labs.run(subject, n)
    assert report['sha256'] == sha({k:v for k,v in report.items() if k != 'sha256'})
    encoded = json.dumps(report, allow_nan=False)
    assert len(encoded.encode()) < 65536
    assert len(report['rows']) <= 99
    assert report['limitation'] and not report['physical_experiment']
    assert not report['external_access'] and not report['mastery_certified']


@pytest.mark.parametrize('value', [True, False, 1, 33, -1, 2.0, '2', None])
def test_invalid_parameter(value):
    with pytest.raises(ValueError):
        labs.run('computing', value)


@pytest.mark.parametrize('subject', [None, [], 'physics', ''])
def test_invalid_subject(subject):
    with pytest.raises(ValueError):
        labs.run(subject, 3)


@pytest.mark.parametrize('n', range(2, 33))
def test_computing(n):
    r = labs.run('computing', n)
    assert r['result']['same_results']
    assert r['result']['linear_worst'] == n
    assert r['result']['binary_worst'] == n.bit_length()
    for row in r['rows']:
        target = row['target']
        expected = target if 0 <= target < n else None
        assert row['linear_index'] == row['binary_index'] == expected
        assert row['linear_comparisons'] == (target+1 if expected is not None else n)


@pytest.mark.parametrize('n', range(2, 33))
def test_ai(n):
    r = labs.run('ai', n)
    for row in r['rows']:
        t = row['threshold']
        tp = max(0, min(n, n+2-t))
        fp = max(0, min(n, n-t))
        assert (row['tp'],row['fp'],row['fn'],row['tn']) == (tp,fp,n-tp,n-fp)
        assert row['precision'] == (str(F(tp,tp+fp)) if tp+fp else None)
        assert F(row['recall']) == F(tp,n)
        assert F(row['accuracy']) == F(tp+n-fp,2*n)
        assert F(row['f1']) == F(2*tp,n+tp+fp)
    assert r['rows'][-1]['precision'] is None
    best = max(F(row['f1']) for row in r['rows'])
    assert F(r['result']['best_observed_f1']) == best
    assert r['result']['best_thresholds'] == [row['threshold'] for row in r['rows'] if F(row['f1']) == best]


@pytest.mark.parametrize('n', [2,3,16,31,32])
def test_robotics(n):
    r = labs.run('robotics', n)
    for row in r['rows']:
        expected = (1-F(row['gain']))**row['step']
        assert F(row['signed_error']) == expected
        assert F(row['position']) == 1-expected
    assert r['result']['final_absolute_errors'] == {'1/2':str(F(1,2**n)), '3/2':str(F(1,2**n)), '2':'1'}


@pytest.mark.parametrize('n', [2,3,16,31,32])
def test_electronics(n):
    r = labs.run('electronics', n)
    for row in r['rows']:
        load = row['normalized_load']
        assert F(row['normalized_voltage']) == F(load, 2*load+1)
        assert F(row['voltage_drop_from_unloaded']) == F(1, 4*load+2)
    assert F(r['result']['final_loaded_voltage']) < F(1,2)


@pytest.mark.parametrize('n', [2,3,16,31,32])
def test_telecommunications(n):
    r = labs.run('telecommunications', n)
    fractions = [F(row['useful_fraction']) for row in r['rows']]
    assert fractions == sorted(set(fractions))
    assert fractions[-1] == F(n,n+4)
    assert all(row['payload_bytes']+row['overhead_bytes'] == row['total_bytes'] for row in r['rows'])


@pytest.mark.parametrize('n', [2,3,16,31,32])
def test_defensive_security(n):
    r = labs.run('cybersecurity', n)
    actions = ('read', 'write', 'delete')
    for row in r['rows']:
        index, bit = row['fictional_subject'], actions.index(row['action'])
        assert row['allowed'] == bool((index & (index//2)) & (1 << bit))
        assert row['allowed'] == (row['policy_1_allows'] and row['policy_2_allows'])
    assert r['result']['allowed_count']+r['result']['denied_count'] == 3*n
    assert all(not row['allowed'] for row in r['rows'][:3])


def test_package_import():
    from tools import athena_technology_teaching, athena_technology_labs
    assert athena_technology_teaching.coverage() == teaching.coverage()
    assert athena_technology_labs.run('ai', 2) == labs.run('ai',2)
