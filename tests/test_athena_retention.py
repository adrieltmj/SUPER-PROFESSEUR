import sqlite3
import pytest
from athena_retention import RetentionStore, DAY, next_question, CONCEPTS
from athena_adaptive_pedagogy import ScienceTutor, ALTERNATES
from athena_fundamental_advanced import coverage
from test_athena_adaptive_pedagogy import answer

KEY = b'k'*32


def setup(tmp_path,target='physics:1'):
    now=[100*DAY]
    store=RetentionStore(tmp_path/'progress.db',KEY,clock=lambda:now[0])
    s=store.start(target,2)
    s=store.act(s['session_id'],0,'attempt',s['question']['id'],answer(target,2))
    tutor=ScienceTutor(target,2)
    a=ALTERNATES[target][2] if target in ALTERNATES else answer(target,tutor._transfer_seed)
    s=store.act(s['session_id'],1,'attempt',s['question']['id'],a)
    return store,s['session_id'],now


def correct(store,ident):
    with store._connect() as db:
        state=store._read(db,ident)
    seed,p=next_question(state)
    return CONCEPTS[state['target']][seed][2] if state['target'] in CONCEPTS else answer(state['target'],seed)


def submit(store,ident,response):
    s=store.review_status(ident)
    return store.submit(ident,s['revision'],s['question']['id'],response)


def test_schedule(tmp_path):
    store,i,now=setup(tmp_path)
    s=store.enroll(i); assert s['due_at']==now[0]+DAY and s['question'] is None
    now[0]+=DAY
    q=store.review_status(i)['question']; assert q
    s=submit(store,i,correct(store,i))
    assert s['passed'] and s['due_at']==now[0]+3*DAY and s['delayed_correct_count']==1
    now[0]+=3*DAY
    assert store.review_status(i)['question']['question']!=q['question']
    s=submit(store,i,'999999'); assert not s['passed'] and s['due_at']==now[0]+DAY
    assert s['consecutive_correct']==0 and not s['retention_certified']


def test_early_duplicate_stale(tmp_path):
    store,i,now=setup(tmp_path); store.enroll(i)
    with pytest.raises(ValueError): store.enroll(i)
    with pytest.raises(ValueError): store.submit(i,0,'x','3')
    now[0]+=DAY; q=store.review_status(i)['question']['id']
    submit(store,i,correct(store,i))
    with pytest.raises(ValueError): store.submit(i,0,q,'3')


def test_resume(tmp_path):
    store,i,now=setup(tmp_path); store.enroll(i); now[0]+=DAY
    a=store.review_status(i)
    assert RetentionStore(tmp_path/'progress.db',KEY,clock=lambda:now[0]).review_status(i)==a


def test_incomplete(tmp_path):
    store=RetentionStore(tmp_path/'p.db',KEY)
    s=store.start('physics:1',2)
    with pytest.raises(ValueError): store.enroll(s['session_id'])


def test_tamper(tmp_path):
    store,i,now=setup(tmp_path); store.enroll(i)
    with sqlite3.connect(tmp_path/'progress.db') as db: db.execute('UPDATE reviews SET payload=?',(b'{}',))
    with pytest.raises(ValueError): store.review_status(i)


def test_clock_rollback(tmp_path):
    store,i,now=setup(tmp_path); store.enroll(i); now[0]-=1
    with pytest.raises(ValueError): store.review_status(i)


@pytest.mark.parametrize('target',sorted(CONCEPTS))
def test_fixed_concepts(tmp_path,target):
    store,i,now=setup(tmp_path,target); store.enroll(i); now[0]+=DAY
    q=store.review_status(i)['question']['question']
    s=submit(store,i,correct(store,i)); now[0]=s['due_at']
    assert store.review_status(i)['question']['question']!=q
    s=submit(store,i,correct(store,i)); assert s['exhausted'] and s['due_at'] is None


def test_origin_tamper(tmp_path):
    store,i,now=setup(tmp_path); store.enroll(i)
    with sqlite3.connect(tmp_path/'progress.db') as db: db.execute('DELETE FROM sessions')
    with pytest.raises(ValueError): store.review_status(i)


@pytest.mark.parametrize('target',coverage()['targets_with_example'])
def test_all_targets(tmp_path,target):
    store,i,now=setup(tmp_path,target); store.enroll(i); now[0]+=DAY
    q=store.review_status(i)['question']
    t=ScienceTutor(target,2)
    assert q['question'] not in (t._practice['question'],t._transfer['question'])
    assert submit(store,i,correct(store,i))['passed']


def test_review_limit(tmp_path):
    store,i,now=setup(tmp_path); s=store.enroll(i)
    for step in range(8):
        now[0]=s['due_at']; s=submit(store,i,correct(store,i))
        assert s['consecutive_correct']==step+1
        if step==4: assert s['due_at']==now[0]+30*DAY
    assert s['exhausted'] and s['review_count']==8
