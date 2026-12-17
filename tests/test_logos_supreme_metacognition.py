import hashlib
import hmac
import json
import pytest
from logos_code_metacognition import signing_message
from test_logos_supreme_integration import session, backend, evidence, KEY

EVAL = b'e'*32
MODEL, SUITE = 'a'*64, 'b'*64


def batch(n=40, passes=20):
    return {'model': MODEL, 'suite': SUITE, 'observations': [
        {'task': f'{i:064x}', 'skill': 'coding', 'confidence': .9, 'passed': i<passes}
        for i in range(n)]}


def sign(b, key=EVAL):
    return hmac.new(key, signing_message(b), hashlib.sha256).hexdigest()


def configure(s, b=None):
    b = batch() if b is None else b
    return s.configure_calibration(b, sign(b), EVAL, model=MODEL, suite=SUITE)


def test_role_guidance():
    s = session(); configure(s)
    assert s.strategy()['recommendation'] == 'collect_evidence'
    s.model_step(backend())
    assert s.strategy()['recommendation'] == 'prioritize_external_verification'
    def check(text):
        assert 'elevated error risk' in json.loads(text)['task']
        return backend('x=2')(text)
    s.model_step(check)
    assert s.status()['stage'] == 'TESTER' and not s.status()['ready_for_release']


def test_good_still_requires_test():
    s = session(); configure(s, batch(passes=40)); s.model_step(backend())
    assert s.strategy()['recommendation'] == 'continue_with_verification'
    s.model_step(backend('x=2'))
    with pytest.raises(ValueError): s.model_step(backend())
    s.accept_test(*evidence(s.test_job())); s.model_step(backend()); s.model_step(backend())
    assert s.status()['review_pending'] and not s.status()['ready_for_release']


def test_no_calibration():
    s = session(); assert s.calibration_report() is None and s.strategy() is None


def test_tampered():
    s = session(); b = batch(); t = sign(b); b['observations'][0]['passed'] = False
    with pytest.raises(ValueError): s.configure_calibration(b, t, EVAL, model=MODEL, suite=SUITE)
    assert s.calibration_report() is None


def test_wrong_identity():
    s = session(); b = batch()
    with pytest.raises(ValueError): s.configure_calibration(b, sign(b), EVAL, model='c'*64, suite=SUITE)


def test_distinct_key():
    s = session(); b = batch()
    with pytest.raises(ValueError): s.configure_calibration(b, sign(b, KEY), KEY, model=MODEL, suite=SUITE)


def test_immutable_configuration():
    s = session(); r = configure(s); r['skills']['coding']['recommendation'] = 'other'
    assert s.calibration_report()['skills']['coding']['recommendation'] == 'prioritize_external_verification'
    with pytest.raises(ValueError): configure(s)
    s = session(); s.model_step(backend())
    with pytest.raises(ValueError): configure(s)


def test_small_sample():
    s = session(); configure(s, batch(n=3, passes=3)); s.model_step(backend())
    assert s.strategy()['recommendation'] == 'collect_evidence'


def test_no_secret_disclosure():
    s = session(); configure(s)
    def check(text):
        assert MODEL not in text and EVAL.decode() not in text and 'observations' not in text
        assert 'Calibration guidance' in json.loads(text)['task']
        return backend()(text)
    s.model_step(check)
