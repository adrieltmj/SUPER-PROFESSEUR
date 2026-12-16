import pytest
from super_professeur.sapiens_v7_logic import audit, corpus, grade, parse


def test_corpus():
    a=audit(); assert (a['train_examples'],a['feedback_examples'],a['groups'])==(144,48,48)
    assert not a['training_enabled'] and not a['neural_mastery_verified']


@pytest.mark.parametrize('output',['N1*N2','EXPR: N103','EXPR: N1**N2','EXPR: N1//N2','EXPR: N1+','EXPR: N1 N2','EXPR: 17*3','EXPR: N1+100','EXPR: N1*N2\nextra','EXPR: N1/N2','EXPR: N1*N3','EXPR: N1FEE-N1FEE'])
def test_reject(output):
    assert not grade(corpus()[0],output)['correct']


def test_commutative():
    assert grade(corpus()[0],'EXPR: N2*N1')['correct']


def test_noncommutative():
    assert parse('N1-N2',False)[0]!=parse('N2-N1',False)[0]
    assert parse('N1/N2',False)[0]!=parse('N2/N1',False)[0]


def test_distinct_metrics():
    r=grade(corpus()[0],'EXPR: N1+N2')
    assert r['format_correct'] and r['syntax_valid'] and r['references_correct'] and not r['operation_correct']


def test_precedence():
    assert parse('N1+N2*N3',False)[0]!=parse('(N1+N2)*N3',False)[0]


def test_percentage():
    row=next(r for r in corpus() if r['family']=='percentage')
    assert grade(row,row['chosen'])['correct']
    assert not grade(row,'EXPR: N1*N2')['correct']


def test_balance():
    rows=corpus()
    for family in {r['family'] for r in rows}:
        for lang in ('en','fr'):
            assert sum(r['family']==family and r['language']==lang and r['split']=='feedback' for r in rows)==4
