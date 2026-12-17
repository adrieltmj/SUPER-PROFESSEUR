import pytest
from athena_science_evaluation import exam, evaluate, overlap_check, _bank
from athena_science_corpus import generate
from logos_code_execution_policy import sha

MODEL='a'*64


def batch():
    return {'model':MODEL,'exam':exam()['exam_sha256'],'responses':[
        {'id':ident,'answer':ref,'unit':p['unit'],'abstain':False} for ident,(p,ref) in _bank().items()]}


def test_exam():
    e=exam(); assert len(e['tasks'])==18 and len({r['subject'] for r in e['tasks']})==6
    assert all('reference' not in r and 'answer' not in r for r in e['tasks'])
    assert e==exam() and not e['independent']


def test_perfect_fixture():
    r=evaluate(batch(),model=MODEL)
    assert r['correct']==r['total']==18 and len(r['by_subject'])==6
    assert all(v=={'correct':3} for v in r['by_subject'].values())
    assert not r['qualified'] and not r['hallucination_rate_established']
    assert r['report_sha256']==sha({k:v for k,v in r.items() if k!='report_sha256'})


def test_different_results():
    b=batch(); rows=b['responses']
    rows[0]['answer']='7'; rows[1].update(answer='',unit='',abstain=True)
    rows[2]['answer']='unknown'; rows[3]['unit']='J'; rows[4]['answer']='16/2'
    r=evaluate(b,model=MODEL)
    assert r['correct']==14
    assert r['by_subject']['mathematics']=={'incorrect':1,'abstained':1,'invalid_format':1}
    assert r['by_subject']['physics']=={'wrong_unit':1,'correct':2}


def test_exact_fraction():
    b=batch(); row=next(x for x in b['responses'] if x['answer']=='301/100')
    row['answer']='3,01'; assert evaluate(b,model=MODEL)['correct']==18


@pytest.mark.parametrize('bad',['1/0','nan','1e1','1 + 2'])
def test_invalid_numbers(bad):
    b=batch(); b['responses'][0]['answer']=bad
    assert evaluate(b,model=MODEL)['by_subject']['mathematics']['invalid_format']==1


@pytest.mark.parametrize('fault',['missing','duplicate','unknown','model','exam','abstain','type','schema'])
def test_invalid_batch(fault):
    b=batch(); rows=b['responses']
    if fault=='missing': rows.pop()
    if fault=='duplicate': rows[1]=rows[0]
    if fault=='unknown': rows[0]['id']='f'*64
    if fault=='model': b['model']='f'*64
    if fault=='exam': b['exam']='f'*64
    if fault=='abstain': rows[0]['abstain']=True
    if fault=='type': rows[0]['abstain']=1
    if fault=='schema': rows[0]['reasoning']='x'
    with pytest.raises(ValueError): evaluate(b,model=MODEL)


def test_overlap():
    rows=generate(); assert overlap_check(rows['train'])=={'exact_overlap':[],'semantic_checked':False}
    q=exam()['tasks'][0]['question']; assert len(overlap_check([{'prompt':q.upper()}])['exact_overlap'])==1
