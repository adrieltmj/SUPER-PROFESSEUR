import json
import pytest
from concurrent.futures import ThreadPoolExecutor
from super_professeur import titan_adaptive as t
from super_professeur.sapiens_neural_bridge import prepare


def proposal(n=0):
    return json.dumps(dict(tool='polynomial_identity',arguments=dict(left=[dict(powers=[0],coefficient=str(n))],right=[dict(powers=[0],coefficient=str(n))],variables=1,language='fr')))


def run(session, raw):
    return session.run(raw, prepare(raw)['proposal_sha256'])


@pytest.mark.parametrize('cpus,ram,tier',[(4,None,'blocked'),(4,255*t.MIB,'blocked'),(4,256*t.MIB,'limited'),(1,4096*t.MIB,'limited'),(2,1024*t.MIB,'standard')])
def test_policy(cpus,ram,tier):
    p=t.policy(cpus,ram); assert p['tier']==tier and not p['remote_authorized'] and not p['training_authorized']


@pytest.mark.parametrize('cpu,ram',[(True,1),(0,1),(1,True),(1,-1)])
def test_invalid(cpu,ram):
    with pytest.raises(ValueError): t.policy(cpu,ram)


def test_charge():
    s=t.ScienceSession(2,1024*t.MIB); r=run(s,proposal())
    assert r['result']['status']=='proved' and s.snapshot()['remaining_units']==249992
    assert s.snapshot()['remaining_calls']==9


def test_no_approval():
    s=t.ScienceSession(2,1024*t.MIB); before=s.snapshot()
    with pytest.raises(PermissionError): s.run(proposal())
    assert s.snapshot()==before


def test_replay():
    s=t.ScienceSession(2,1024*t.MIB); run(s,proposal())
    with pytest.raises(PermissionError,match='consumed'): run(s,proposal())


def test_blocked():
    with pytest.raises(PermissionError,match='budget'): run(t.ScienceSession(2,None),proposal())


def test_calls():
    s=t.ScienceSession(1,1024*t.MIB)
    for i in range(3): run(s,proposal(i))
    with pytest.raises(PermissionError,match='budget'): run(s,proposal(3))


def test_work_budget():
    s=t.ScienceSession(1,1024*t.MIB)
    raw=json.dumps(dict(tool='oscillator_cycle',arguments=dict(fitting=[1,2,3],reserved=list(range(4,12)),duration=6,steps=1000,tolerance='1/10000')))
    with pytest.raises(PermissionError,match='budget'): run(s,raw)
    assert s.snapshot()['remaining_calls']==3


def test_failure_charged(monkeypatch):
    s=t.ScienceSession(2,1024*t.MIB)
    def fail(*a): raise ArithmeticError('failed')
    monkeypatch.setattr(t,'execute',fail)
    with pytest.raises(ArithmeticError): run(s,proposal())
    assert s.snapshot()['remaining_calls']==9
    with pytest.raises(PermissionError): run(s,proposal())


def test_concurrent():
    s=t.ScienceSession(1,1024*t.MIB)
    def try_run(i):
        try: run(s,proposal()); return True
        except PermissionError: return False
    with ThreadPoolExecutor(max_workers=4) as pool: assert sum(pool.map(try_run,range(4)))==1
