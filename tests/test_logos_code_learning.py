import hashlib
import hmac
import pytest
from logos_code_execution_policy import make_job, sha, canonical
from logos_code_learning import quarantine, review_message

V, R = b'v'*32, b'r'*32


def ev(candidate, passed, suite='b'*64):
    job = make_job(candidate, suite, 'local/test@sha256:'+'d'*64)
    record = {'job_sha256': sha(job), 'isolation_verified': True, 'passed': passed,
              'tests': 3, 'result_sha256': 'e'*64}
    return {'job':job,'record':record,'tag':hmac.new(V,canonical(record),hashlib.sha256).hexdigest()}


def sign(row):
    row['review_tag'] = hmac.new(R, review_message(row), hashlib.sha256).hexdigest()
    return row


def row(answer='fix x', prompt='why x', family='repair'):
    return sign({'scope':'f'*64,'family':family,'prompt':prompt,'answer':answer,
                 'before':ev('a'*64,False),'after':ev('c'*64,True)})


def run(rows, prompts=(), families=()):
    return quarantine(rows,prompts,families,V,R)


def test_pending():
    r=run([row()]); assert r['examples'][0]['status']=='pending_review'
    assert not r['training_authorized'] and not r['corpus_modified']
    assert 'answer' not in r['examples'][0]


def test_conflicts():
    r=run([row(),row('alternative')]); assert all('conflicting_answers' in x['reasons'] for x in r['examples'])


def test_duplicate():
    r=run([row(),row()]); assert r['examples'][1]['reasons']==['duplicate_example']


def test_protected_prompt():
    assert run([row()], [sha('why x')])['examples'][0]['reasons']==['protected_evaluation']


def test_protected_family():
    assert run([row()], families=['repair'])['examples'][0]['status']=='blocked'


def test_tampered_review():
    a=row(); a['answer']='other'
    with pytest.raises(ValueError): run([a])


def test_tampered_evidence():
    a=row(); a['after']['record']['tests']=4
    with pytest.raises(ValueError): run([sign(a)])


@pytest.mark.parametrize('before,after', [(True,True),(False,False)])
def test_not_repair(before,after):
    a=row(); a['before']=ev('a'*64,before); a['after']=ev('c'*64,after)
    with pytest.raises(ValueError): run([sign(a)])


def test_same_candidate():
    a=row(); a['after']=ev('a'*64,True)
    with pytest.raises(ValueError): run([sign(a)])


def test_different_suite():
    a=row(); a['after']=ev('c'*64,True,'0'*64)
    with pytest.raises(ValueError): run([sign(a)])


def test_replay():
    a=row()
    with pytest.raises(ValueError): run([a,a])


def test_separate_keys():
    with pytest.raises(ValueError): quarantine([],[],[],V,V)


def test_size():
    with pytest.raises(ValueError): run([row(answer='x'*16385)])
