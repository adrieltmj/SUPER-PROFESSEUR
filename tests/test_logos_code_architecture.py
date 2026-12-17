import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import pytest
from logos_code_architecture import analyze, impact, cycles


def test_relative_and_absolute():
    r = analyze({'p/__init__.py': '', 'p/a.py': 'from . import b',
                 'p/b.py': 'import p.c', 'p/c.py': 'import json'})
    assert r['dependencies']['p.a'] == ['p', 'p.b']
    assert r['dependencies']['p.b'] == ['p.c']
    assert r['unresolved_or_external']['p.c'] == ['json']
    assert not r['errors']


def test_parent_relative():
    r = analyze({'p/__init__.py': '', 'p/q/__init__.py': '',
                 'p/b.py': '', 'p/q/a.py': 'from .. import b'})
    assert r['dependencies']['p.q.a'] == ['p', 'p.b']


def test_impact():
    assert impact({'a':['b'], 'b':['c'], 'c':[], 'd':[]}, ['c']) == ['a','b','c']


def test_cycles():
    assert cycles({'a':['b'], 'b':['a','c'], 'c':[], 'd':['d']}) == [['a','b'],['d']]


def test_no_cycle():
    assert cycles({'a':['b'], 'b':[]}) == []


def test_syntax_error():
    assert 'a' in analyze({'a.py':'def :'})['errors']


def test_no_execution():
    assert not analyze({'a.py':'raise RuntimeError("do not execute")'})['errors']


@pytest.mark.parametrize('path', ['../a.py','/a.py','a.txt','a-b.py','a\\b.py'])
def test_bad_paths(path):
    with pytest.raises(ValueError): analyze({path:''})


def test_duplicate_module():
    with pytest.raises(ValueError): analyze({'p.py':'','p/__init__.py':''})


def test_invalid_relative():
    assert 'a' in analyze({'a.py':'from . import x'})['errors']


def test_unknown_impact():
    with pytest.raises(ValueError): impact({'a':[]}, ['b'])


def test_large_chain():
    graph={str(i):[str(i+1)] if i<1999 else [] for i in range(2000)}
    assert not cycles(graph)
    assert len(impact(graph,['1999'])) == 2000
