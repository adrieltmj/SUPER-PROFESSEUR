import pytest
from super_professeur.sapiens_v7_calculation import audit,corpus,evaluate,grade


def test_corpus():
    a=audit(); assert (a['train_examples'],a['feedback_examples'],a['groups'])==(144,48,48)
    assert not a['training_enabled'] and not a['neural_mastery_verified']

@pytest.mark.parametrize('expression,quantities,percent,expected',[
 ('N1+N2',{'N1':'2','N2':'3'},False,'5'),
 ('N1-N2',{'N1':'2','N2':'3'},False,'-1'),
 ('N1*N2',{'N1':'2/3','N2':'9'},False,'6'),
 ('N1/N2',{'N1':'2','N2':'3'},False,'2/3'),
 ('N1*N2/100',{'N1':'25','N2':'15'},True,'15/4'),
 ('(N1*N2+N3*N4)/(N1+N3)',{'N1':'2','N2':'3','N3':'4','N4':'5'},False,'13/3'),
 ('N1+N2*N3',{'N1':'2','N2':'3','N3':'4'},False,'14'),
])
def test_exact(expression,quantities,percent,expected):
    r=evaluate(expression,quantities,percent); assert r['answer']==expected and r['trace'][-1]['result']==expected

@pytest.mark.parametrize('expression',['N1/0','N1/N3','N103+N2','N1**N2','N1//N2','N1+100','N1 N2','N1+','1+0','N1','__import__("os")'])
def test_reject(expression):
    with pytest.raises(ValueError): evaluate(expression,{'N1':'2','N2':'3'})

@pytest.mark.parametrize('output',['ANSWER: 22/0','ANSWER: NaN','ANSWER: 22.0','ANSWER: 22\nextra','22','ANSWER: 23'])
def test_wrong(output):
    assert not grade(corpus()[0],output)['correct']


def test_equivalent_fraction():
    assert grade(corpus()[0],'ANSWER: 44/2')['correct']


def test_paired_corrections():
    for a,b in zip(corpus()[::2],corpus()[1::2]):
        assert a['group']==b['group'] and a['chosen']==b['chosen'] and a['prompt']!=b['prompt']
