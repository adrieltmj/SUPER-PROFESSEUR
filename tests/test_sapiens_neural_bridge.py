import json
import pytest
from super_professeur import sapiens_neural_bridge as bridge
from super_professeur.veritas_supreme import digest


def raw(tool, **args):
    return json.dumps(dict(tool=tool, arguments=args))


def identity():
    return raw('polynomial_identity',left=[dict(powers=[1],coefficient='1')],right=[dict(powers=[1],coefficient='1')],variables=1,language='fr')


def run(text):
    return bridge.execute(text,bridge.prepare(text)['proposal_sha256'])


def test_prepare_only(monkeypatch):
    def fail(**args): raise AssertionError('Must not execute')
    monkeypatch.setattr(bridge,'build_lesson',fail)
    assert not bridge.prepare(identity())['execution_authorized']


def test_identity():
    r=run(identity()); assert r['result']['status']=='proved' and r['result']['verification']['claim_verified']
    assert r['report_sha256']==digest({k:v for k,v in r.items() if k!='report_sha256'})


def test_sequence():
    r=run(raw('sequence_discovery',training=['0','1','4','9'],reserved=['16','25'],max_degree=8))
    assert r['result']['candidate']['degree']==2 and not r['result']['universal_proof']


def test_oscillator():
    r=run(raw('oscillator_cycle',fitting=[1,2,3],reserved=[4,5],duration=6,steps=120,tolerance='1/10000'))
    assert r['result']['status']=='consistent_synthetic_model' and not r['result']['empirical_validation']


def test_permission():
    with pytest.raises(PermissionError): bridge.execute(identity())
    with pytest.raises(PermissionError): bridge.execute(identity(),'0'*64)


def test_changed_proposal():
    text=identity(); approval=bridge.prepare(text)['proposal_sha256']
    with pytest.raises(PermissionError): bridge.execute(text.replace('"fr"','"en"'),approval)


def test_locked():
    r=run(identity())
    assert not any(r[k] for k in ('model_invoked','model_intent_verified','training_authorized','network_authorized','automatic_publication','novelty_verified'))


@pytest.mark.parametrize('text', ['{}','[]','{"tool":"x","tool":"y","arguments":{}}',raw('shell',command='ls'),raw('polynomial_identity',left=[],right=[],variables=True,language='fr'),raw('polynomial_identity',left=[],right=[],variables=1,language='fr',training_authorized=True),raw('sequence_discovery',training=['0']*4,reserved=['1/0','0'],max_degree=8),raw('oscillator_cycle',fitting=[1,2,3],reserved=[3,4],duration=6,steps=120,tolerance='0'),raw('oscillator_cycle',fitting=[1,2,3],reserved=[4,5],duration=20,steps=20,tolerance='0'),' '*16385])
def test_rejected(text):
    with pytest.raises(ValueError): bridge.prepare(text)
