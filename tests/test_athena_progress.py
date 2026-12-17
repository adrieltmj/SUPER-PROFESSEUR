import sqlite3
import pytest
from athena_progress import ProgressStore
from test_athena_adaptive_pedagogy import answer
from athena_adaptive_pedagogy import ScienceTutor

KEY = b'k'*32


def start(tmp_path):
    p = tmp_path/'progress.db'
    store = ProgressStore(p, KEY)
    return p, store, store.start('physics:1', 2)


def act(store, s, action, response=None):
    return store.act(s['session_id'], s['revision'], action, s['question']['id'], response)


def test_resume(tmp_path):
    p, store, s = start(tmp_path)
    s = act(store, s, 'hint')
    resumed = ProgressStore(p, KEY).resume(s['session_id'])
    assert resumed == {k:v for k,v in s.items() if k!='feedback'}
    assert resumed['hints']==1 and resumed['revision']==1


def test_stale_revision(tmp_path):
    _, store, s = start(tmp_path)
    act(store, s, 'hint')
    with pytest.raises(ValueError): act(store, s, 'attempt', '3')
    assert store.resume(s['session_id'])['revision']==1


def test_invalid_does_not_write(tmp_path):
    _,store,s = start(tmp_path)
    with pytest.raises(ValueError): act(store,s,'attempt','1/0')
    assert store.resume(s['session_id'])==s


def test_transfer(tmp_path):
    p,store,s = start(tmp_path)
    s=act(store,s,'attempt',answer('physics:1',2))
    seed=ScienceTutor('physics:1',2)._transfer_seed
    s=act(store,s,'attempt',answer('physics:1',seed))
    assert s['practice_and_near_transfer_observed'] and not s['retention_verified']
    assert not s['mastery_certified'] and not s['learner_identity_verified']
    assert ProgressStore(p,KEY).resume(s['session_id'])['phase']=='complete'


def test_skipped_practice(tmp_path):
    _,store,s = start(tmp_path)
    s=act(store,s,'skip')
    s=act(store,s,'attempt',answer('physics:1',ScienceTutor('physics:1',2)._transfer_seed))
    assert s['near_transfer_observed'] and not s['practice_and_near_transfer_observed']


def test_tamper(tmp_path):
    p,store,s = start(tmp_path)
    with sqlite3.connect(p) as db:
        db.execute('UPDATE sessions SET payload=?',(b'{}',))
    with pytest.raises(ValueError): store.resume(s['session_id'])


def test_wrong_key(tmp_path):
    p,_,s = start(tmp_path)
    with pytest.raises(ValueError): ProgressStore(p,b'z'*32).resume(s['session_id'])


def test_cross_session_copy(tmp_path):
    p,store,s = start(tmp_path)
    other=store.start('physics:1',3)
    with sqlite3.connect(p) as db:
        raw,tag=db.execute('SELECT payload,tag FROM sessions WHERE id=?',(s['session_id'],)).fetchone()
        db.execute('UPDATE sessions SET payload=?,tag=? WHERE id=?',(raw,tag,other['session_id']))
    with pytest.raises(ValueError): store.resume(other['session_id'])


def test_event_bound(tmp_path):
    _,store,s = start(tmp_path)
    for _ in range(2):
        s=act(store,s,'hint')
        for _ in range(3): s=act(store,s,'attempt','0')
    assert s['phase']=='complete' and s['revision']==8
    assert not s['practice_and_near_transfer_observed']
    with pytest.raises(ValueError): store.act(s['session_id'],8,'hint','x')


def test_invalid_key(tmp_path):
    with pytest.raises(ValueError): ProgressStore(tmp_path/'p',b'short')
