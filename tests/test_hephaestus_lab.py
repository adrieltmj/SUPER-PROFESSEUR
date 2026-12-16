import math
import pytest
from super_professeur.hephaestus_lab import experiment, digest


def test_accuracy():
    r=experiment(1,0,6,60)
    e,k,f=r['runs']
    assert f['max_state_error'] < k['max_state_error'] < e['max_state_error']
    assert f['max_energy_drift'] < k['max_energy_drift'] < e['max_energy_drift']
    assert r['refinement_improves']


@pytest.mark.parametrize('x,v',[(1,0),(0,1),(-2,3),(0,0)])
def test_analytic(x,v):
    r=experiment(x,v,2,100); a,b=r['runs'][-1]['final']
    assert a==pytest.approx(x*math.cos(2)+v*math.sin(2),abs=1e-8)
    assert b==pytest.approx(v*math.cos(2)-x*math.sin(2),abs=1e-8)


def test_commitment():
    r=experiment(1,2,1,40)
    assert r['inputs_sha256']==digest(r['inputs'])
    assert r['report_sha256']==digest({k:v for k,v in r.items() if k!='report_sha256'})
    assert r==experiment(1,2,1,40)


def test_scope():
    r=experiment(1,0,1,20)
    assert r['simulation_only'] and not r['empirical_validation'] and not r['independent_review'] and not r['training_authorized']


@pytest.mark.parametrize('args',[(True,0,1,20),(float('nan'),0,1,20),(1,float('inf'),1,20),(101,0,1,20),(1,0,0,20),(1,0,21,100),(1,0,1,19),(1,0,1,5001),(1,0,1,True),(1,0,20,20)])
def test_invalid(args):
    with pytest.raises(ValueError): experiment(*args)
