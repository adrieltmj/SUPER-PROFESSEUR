import pytest
from super_professeur.sapiens_v7_generalization import audit, corpus, grade, render

def test_audit():
    a=audit(); assert (a['train_examples'],a['transfer_examples'],a['groups'],a['contexts'])==(64,64,64,16)
    assert not a['neural_transfer_verified'] and not a['training_enabled']

@pytest.mark.parametrize('field',['group','context','prompt','id'])
def test_disjoint(field):
    rows=corpus(); assert not {r[field] for r in rows if r['split']=='train'}&{r[field] for r in rows if r['split']=='transfer'}

@pytest.mark.parametrize('family,expected',[('flow','69'),('inventory','24'),('revenue','67'),('percentage','69/100')])
def test_oracles(family,expected):
    for lang in ('en','fr'):
        for transfer in (False,True):
            assert render(family,'test',lang,23,3,2,23,transfer)[1]==expected

@pytest.mark.parametrize('output',['','69','ANSWER: 69/0','ANSWER: 70','ANSWER: 69\nextra','ANSWER: NaN'])
def test_wrong(output): assert not grade(corpus()[0],output)

def test_fraction(): assert grade(corpus()[0],'ANSWER: 138/2')

def test_balance():
    rows=corpus()
    for family in {r['family'] for r in rows}:
        for lang in ('en','fr'):
            assert sum(r['family']==family and r['language']==lang and r['split']=='transfer' for r in rows)==8

def test_tamper():
    rows=corpus(); rows[0]['answer']='100'
    with pytest.raises(ValueError): audit(rows)
