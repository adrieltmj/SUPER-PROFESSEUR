import pytest
from super_professeur.scientific_tool_registry import execute

def test_dynamics():
    pytest.importorskip("pysindy")
    x=[i/10 for i in range(1,21)]
    h=[i/10 for i in range(21,31)]
    r=execute("genesis.dynamics",{"states":x,"derivatives":[-2*v for v in x],"holdout":[[v,-2*v] for v in h]})["result"]
    assert r["holdout_mae"]<1e-6
    assert not r["novelty_verified"]

def test_gas():
    pytest.importorskip("cantera")
    r=execute("cosmos.ideal_gas",{"temperature":300,"pressure":101325})["result"]
    assert 1.1<r["density_kg_m3"]<1.3
    assert r["ideal_gas_residual"]<1e-9
    assert not r["experimental_validation"]

def test_energy():
    pytest.importorskip("openmm")
    r=execute("cosmos.harmonic_energy",{"displacement":0.5,"stiffness":100})["result"]
    assert r["energy_kj_mol"]==pytest.approx(12.5)
    assert r["analytic_error"]<1e-10

def test_diffusion():
    pytest.importorskip("fipy")
    r=execute("cosmos.diffusion",{"left":0,"right":1,"cells":40})["result"]
    assert len(r["values"])==40
    assert r["max_analytic_error"]<1e-8

def test_dynamics_leakage():
    pytest.importorskip("pysindy")
    with pytest.raises(ValueError,match="overlapping"):
        execute("genesis.dynamics",{"states":[1,2,3,4,5],"derivatives":[2,4,6,8,10],"holdout":[[v,2*v] for v in range(1,6)]})
