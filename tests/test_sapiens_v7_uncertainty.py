import pytest
from super_professeur.sapiens_v7_uncertainty import audit, corpus, grade


def test_audit():
    a = audit()
    assert (a['train_examples'],a['feedback_examples'],a['groups']) == (192,64,32)
    assert a['feedback_status_counts'] == {'SOLVABLE':32,'UNKNOWN':16,'CONFLICT':16}
    assert not a['training_enabled'] and not a['neural_mastery_verified']


@pytest.mark.parametrize('output', ['', '100', 'UNKNOWN', 'SOLVABLE: 36\nextra', 'SOLVABLE: 36/0', 'SOLVABLE: NaN', 'SOLVABLE: 37', 'UNKNOWN: DURATION', 'CONFLICT: RATE', 'UNKNOWN: SERIAL', 'SOLVABLE: RATE'])
def test_wrong(output):
    assert not grade(corpus()[0],output)['correct']


def test_equivalent_fraction():
    assert grade(corpus()[0],'SOLVABLE: 72/2')['correct']


def test_contrasts():
    complete, missing, conflict, distractor = corpus()[:4]
    assert {r['group'] for r in (complete,missing,conflict,distractor)} == {complete['group']}
    assert complete['chosen']==distractor['chosen']=='SOLVABLE: 36'
    assert missing['chosen']=='UNKNOWN: RATE' and conflict['chosen']=='CONFLICT: RATE'
    assert all(grade(r,r['chosen'])['correct'] for r in (complete,missing,conflict,distractor))
    assert not grade(missing,complete['chosen'])['correct']
    assert not grade(complete,missing['chosen'])['correct']


def test_status_detail_separate():
    missing=corpus()[1]
    result=grade(missing,'UNKNOWN: DURATION')
    assert result['format_correct'] and result['status_correct'] and not result['detail_correct']


def test_balance():
    rows=corpus()
    for family in {r['family'] for r in rows}:
        for lang in ('en','fr'):
            feedback=[r for r in rows if r['family']==family and r['language']==lang and r['split']=='feedback']
            assert len(feedback)==8
            assert {r['detail'] for r in feedback if r['status']=='UNKNOWN'}==set(feedback[0]['fields'])


def test_always_abstain_fails():
    assert not any(grade(r,'UNKNOWN: '+r['fields'][0])['correct'] for r in corpus() if r['status']=='SOLVABLE')
