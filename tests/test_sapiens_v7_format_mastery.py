import pytest
from super_professeur.sapiens_v7_format_mastery import audit, corpus, grade


def test_corpus():
    assert audit()['train_examples'] == 48
    assert audit()['feedback_examples'] == 16
    assert audit()['training_enabled'] is False
    assert audit()['neural_mastery_verified'] is False
    assert {r['language'] for r in corpus()} == {'en','fr'}


@pytest.mark.parametrize('output', ['N1/N2','N103','N1FEE-N1FEE','100','', 'EXPR: N1+\nANSWER: 13','EXPR: (N1+N2\nANSWER: 13','EXPR: N1+N2\nANSWER: 13/0','EXPR: N1 N2\nANSWER: 13','EXPR: N1+N2\nANSWER: 13\nextra','EXPR: N1+N2\nANSWER: NaN','EXPR: N1+N2\nANSWER: 13.0'])
def test_reject_format(output):
    assert not grade(corpus()[0],output)['correct']


def test_separate_metrics():
    row=corpus()[0]
    assert grade(row,row['chosen'])['correct']
    wrong=grade(row,'EXPR: N1-N2\nANSWER: 13')
    assert wrong['format_correct'] and wrong['references_valid'] and not wrong['correct']
    ref=grade(row,'EXPR: N3+N2\nANSWER: 13')
    assert ref['format_correct'] and not ref['references_valid']
    assert not grade(row,'EXPR: N1+100\nANSWER: 13')['references_valid']
