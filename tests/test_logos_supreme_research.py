import hashlib
import hmac
import pytest
from logos_supreme_research import ResearchSession, dataset_message
from logos_code_reasoning import signing_message
from test_logos_code_reasoning import plan, obs, KEY
from test_logos_scientific_discovery import L, T, V, train, hold


def tag(p, rows):
    return hmac.new(KEY, signing_message(p, rows), hashlib.sha256).hexdigest()


def data():
    return {'inputs': [L,T], 'output': V, 'training': train(), 'holdout': hold()}


def finished():
    p = plan(); s = ResearchSession(p, 10, KEY)
    rows = [obs('setup', True)]
    s.accept_observation(rows, tag(p, rows))
    rows.append(obs('cheap', True))
    s.accept_observation(rows, tag(p, rows))
    return p, s, rows


def data_tag(p, rows, d):
    return hmac.new(KEY, dataset_message(p, rows, d), hashlib.sha256).hexdigest()


def test_full_research():
    p,s,rows = finished(); d = data()
    r = s.evaluate_dataset(d, data_tag(p,rows,d))
    assert r['reasoning']['remaining'] == ['A']
    assert r['discovery']['report']['candidates'][0]['powers'] == [1,-1]
    assert not r['physical_validation'] and not r['teaching_as_fact_authorized']
    assert not r['training_authorized']


def test_wrong_next():
    p=plan(); s=ResearchSession(p,10,KEY); rows=[obs('expensive',True)]
    with pytest.raises(ValueError): s.accept_observation(rows,tag(p,rows))


def test_forged_observation():
    p=plan(); s=ResearchSession(p,10,KEY); rows=[obs('setup',True)]
    t=tag(p,rows); rows[0]['outcome']=False
    with pytest.raises(ValueError): s.accept_observation(rows,t)
    assert s.status()['reasoning']['spent']==0


def test_rewritten_history():
    p=plan(); s=ResearchSession(p,10,KEY); rows=[obs('setup',True)]
    s.accept_observation(rows,tag(p,rows)); rows[0]['outcome']=False
    rows.append(obs('cheap',True))
    with pytest.raises(ValueError): s.accept_observation(rows,tag(p,rows))


def test_discovery_only_after_checks():
    p=plan(); s=ResearchSession(p,10,KEY); d=data()
    with pytest.raises(ValueError): s.evaluate_dataset(d,data_tag(p,[],d))


def test_tampered_data():
    p,s,rows=finished(); d=data(); t=data_tag(p,rows,d); d['holdout'][0]['y']=8
    with pytest.raises(ValueError): s.evaluate_dataset(d,t)
    assert s.status()['discovery'] is None


def test_dataset_bound_to_history():
    p,s,rows=finished(); d=data()
    with pytest.raises(ValueError): s.evaluate_dataset(d,data_tag(p,[],d))


def test_one_shot():
    p,s,rows=finished(); d=data(); t=data_tag(p,rows,d)
    s.evaluate_dataset(d,t)
    with pytest.raises(ValueError): s.evaluate_dataset(d,t)


def test_immutable_status():
    p,s,rows=finished(); p['hypotheses'].clear()
    r=s.status(); r['reasoning']['remaining'].clear()
    assert s.status()['reasoning']['remaining']==['A']


def test_budget():
    s=ResearchSession(plan(),2,KEY)
    assert s.status()['reasoning']['status']=='underdetermined'
