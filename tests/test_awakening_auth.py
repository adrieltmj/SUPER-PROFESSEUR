import pytest
from super_professeur.auth import Auth, AuthError, RateLimited, verify_password
from super_professeur.storage import Store


@pytest.fixture
def setup(tmp_path):
    store = Store(str(tmp_path/'auth.db')); store.initialize()
    clock = [1000]
    auth = Auth(store, 60, clock=lambda: clock[0])
    auth.register('student','long-test-password')
    return store, auth, clock


@pytest.mark.parametrize('encoded',['broken','zz:123','00:00',None,'a'*10000])
def test_corrupt_password_record(setup,encoded):
    _,auth,_ = setup
    assert not verify_password('long-test-password',encoded)
    if encoded is not None:
        with auth.store.connect() as db:
            db.execute('UPDATE users SET password_hash=?',(encoded,))
        with pytest.raises(AuthError): auth.login('student','long-test-password')


@pytest.mark.parametrize('token',[None,123,[], '\ud800', 'é'*43])
def test_malformed_token(setup,token):
    _,auth,_ = setup
    with pytest.raises(AuthError): auth.resolve(token)
    with pytest.raises(AuthError): auth.revoke(token)


def test_expire_and_revoke(setup):
    _,auth,clock = setup
    a=auth.login('student','long-test-password'); b=auth.login('student','long-test-password')
    auth.revoke(a)
    with pytest.raises(AuthError): auth.resolve(a)
    assert auth.resolve(b)['username']=='student'
    clock[0]+=60
    with pytest.raises(AuthError): auth.resolve(b)


def test_session_capacity(setup,monkeypatch):
    from super_professeur import auth as module
    monkeypatch.setattr(module,'MAX_ACTIVE_SESSIONS',2,raising=False)
    _,auth,clock=setup
    a=auth.login('student','long-test-password'); auth.login('student','long-test-password')
    with pytest.raises(AuthError): auth.login('student','long-test-password')
    auth.revoke(a); assert auth.login('student','long-test-password')
    clock[0]+=60; assert auth.login('student','long-test-password')


def test_rate_limit(setup):
    _,auth,clock=setup
    auth.limit('test',maximum=1,window=5)
    with pytest.raises(RateLimited): auth.limit('test',maximum=1,window=5)
    clock[0]+=5; auth.limit('test',maximum=1,window=5)


def test_incomplete_storage(setup):
    store,_,_=setup
    assert store.ready()
    with store.connect() as db: db.execute('DROP TABLE attempts')
    assert not store.ready()
    with pytest.raises(RuntimeError): store.initialize()
