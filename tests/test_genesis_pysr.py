import os
import pytest
from super_professeur.genesis_pysr import discover_symbolic

def rows(start):
    return [[i/10,2*(i/10)+3] for i in range(start,start+15)]

def test_permission():
    with pytest.raises(PermissionError):
        discover_symbolic(rows(0),rows(15),rows(30))

def test_overlap():
    with pytest.raises(ValueError,match="overlapping"):
        discover_symbolic(rows(0),rows(0),rows(30),allow_julia=True)

@pytest.mark.skipif(os.environ.get("SP_PYSR_QUALIFY")!="1",reason="isolated Julia qualification only")
def test_real_symbolic_search():
    r=discover_symbolic(rows(0),rows(15),rows(30),allow_julia=True,iterations=40,tolerance=.1)
    assert r["status"]=="consistent_on_supplied_challenge"
    assert r["selected"]["validation_max_error"]<=.1
    assert not r["novelty_verified"]
