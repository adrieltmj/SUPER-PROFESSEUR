import hashlib
import hmac
import pytest
from logos_code_metacognition import assess, signing_message

KEY = b'k'*32
MODEL, SUITE = 'a'*64, 'b'*64


def batch(n=40, confidence=.9, passes=40):
    return {'model':MODEL, 'suite':SUITE, 'observations':[
        {'task':f'{i:064x}', 'skill':'coding', 'confidence':confidence, 'passed':i<passes}
        for i in range(n)]}


def sign(b):
    return hmac.new(KEY, signing_message(b), hashlib.sha256).hexdigest()


def run(b):
    return assess(b, sign(b), KEY, MODEL, SUITE)


def test_good():
    r=run(batch()); c=r['skills']['coding']
    assert c['pass_rate']==1 and c['wilson_lower_95']>.8
    assert c['recommendation']=='continue_with_verification'
    assert not r['qualified'] and not r['training_authorized']


def test_missing():
    assert run(batch())['skills']['science']['recommendation']=='collect_evidence'


def test_small():
    assert run(batch(3))['skills']['coding']['recommendation']=='collect_evidence'


def test_overconfidence():
    c=run(batch(passes=20))['skills']['coding']
    assert c['confidence_gap']==pytest.approx(.4)
    assert c['brier']==pytest.approx(.41)
    assert c['recommendation']=='prioritize_external_verification'


def test_uncalibrated_success():
    assert run(batch(confidence=.1))['skills']['coding']['recommendation']=='prioritize_external_verification'


def test_tampered():
    b=batch(); tag=sign(b); b['observations'][0]['passed']=False
    with pytest.raises(ValueError): assess(b,tag,KEY,MODEL,SUITE)


def test_wrong_scope():
    b=batch()
    with pytest.raises(ValueError): assess(b,sign(b),KEY,'c'*64,SUITE)


def test_duplicate():
    b=batch(); b['observations'].append(b['observations'][0])
    with pytest.raises(ValueError): run(b)


@pytest.mark.parametrize('field,value', [('confidence',True),('confidence',1.1),('passed',1),('skill','other')])
def test_invalid(field,value):
    b=batch(); b['observations'][0][field]=value
    with pytest.raises(ValueError): run(b)
