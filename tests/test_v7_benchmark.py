from contextlib import nullcontext
import pytest
from super_professeur.sapiens_v7_benchmark import compare, run_benchmark, _sample
from super_professeur.sapiens_v7_titan_host import profile, MIB


def sample(ns, digest='a'*64):
    return {'wall_ns': ns, 'process_cpu_ns': ns, 'digest': digest}


def pairs(base=100, candidate=80):
    return [[sample(base),sample(candidate)] for _ in range(5)]


def test_supported_and_no_automatic_promotion():
    r=compare(pairs())
    assert r['synthetic_candidate_supported'] and r['paired_wins']==5
    assert not r['automatic_promotion'] and not r['neural_performance_measured'] and not r['energy_measured']


def test_small_and_irregular_gain_refused():
    assert not compare(pairs(100,95))['synthetic_candidate_supported']
    p=pairs();p[-1][1]=sample(120)
    assert not compare(p)['synthetic_candidate_supported']
    p=pairs();p[-1][1]=sample(100);p[-2][1]=sample(100)
    assert not compare(p)['synthetic_candidate_supported']


def test_invalid_observations_and_digest():
    for bad in ([],pairs()[:4],[[sample(True),sample(80)]]*5,[[sample(100),sample(80,'b'*64)]]*5):
        with pytest.raises(ValueError):compare(bad)


def test_authorization_and_alternating_order():
    calls=[]
    def measure(w):calls.append(w);return sample(100 if w==1 else 80)
    kwargs=dict(sample=measure,lease=nullcontext,guard=lambda:{'state':'normal'},resources=lambda:profile(4,2048*MIB))
    with pytest.raises(ValueError):run_benchmark(**kwargs)
    assert not calls
    r=run_benchmark(authorized=True,rounds=5,**kwargs)
    assert calls==[1,2,2,1,1,2,2,1,1,2] and r['report']['synthetic_candidate_supported']


def test_refusal_on_resource_or_thermal_pressure():
    def fail(w):pytest.fail('unexpected work')
    with pytest.raises(RuntimeError):run_benchmark(authorized=True,sample=fail,lease=nullcontext,guard=lambda:{'state':'normal'},resources=lambda:profile(1,2048*MIB))
    calls=[]
    def guard():return {'state':'normal' if len(calls)<1 else 'constrained'}
    def measure(w):calls.append(w);return sample(100)
    with pytest.raises(RuntimeError):run_benchmark(authorized=True,sample=measure,lease=nullcontext,guard=guard,resources=lambda:profile(4,2048*MIB))
    assert calls==[1]


def test_real_synthetic_workload_agrees():
    a,b=_sample(1),_sample(2)
    assert a['digest']==b['digest'] and a['wall_ns']>0 and b['wall_ns']>0
