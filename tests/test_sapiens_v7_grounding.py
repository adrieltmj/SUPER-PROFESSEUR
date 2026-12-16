import pytest
from super_professeur.sapiens_v7_grounding import audit, corpus, grade


def test_corpus():
    a = audit()
    assert (a['train_examples'], a['feedback_examples'], a['groups']) == (96,32,32)
    assert not a['training_enabled'] and not a['semantic_mastery_verified']


@pytest.mark.parametrize('output', ['', 'N103', 'USE: N103', 'USE: N1,N1', 'USE: N9', 'USE: N2, N3', 'USE: N2,N3\nextra', 'USE: N1,N2,N3,N4', 'USE: N2'])
def test_reject(output):
    assert not grade(corpus()[0],output)['correct']


def test_position_contrast():
    first,last = corpus()[:2]
    assert first['group']==last['group'] and first['use']!=last['use']
    assert grade(first,first['chosen'])['correct'] and grade(last,last['chosen'])['correct']
    assert not grade(last,first['chosen'])['correct']


def test_order_and_metrics():
    row=corpus()[0]
    assert grade(row,'USE: '+','.join(reversed(row['use'])))['correct']
    wrong=grade(row,'USE: N1,N2,N3')
    assert wrong['format_correct'] and wrong['references_valid'] and not wrong['selection_correct']
    assert not grade(row,'USE: N9')['references_valid']


def test_balance():
    rows=corpus()
    for family in {r['family'] for r in rows}:
        for lang in ('en','fr'):
            assert sum(r['family']==family and r['language']==lang and r['split']=='feedback' for r in rows)==4
