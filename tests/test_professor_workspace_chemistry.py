import pytest
from fastapi.testclient import TestClient
from super_professeur.professor_workspace_chemistry import reference,formula,molar,solution,balance,molecule
from super_professeur.logos_omega_teaching_api import create_app

def test_periodic_table():
    r=reference()
    assert len(r["elements"])==118
    assert all(len(row)==18 for row in r["rows"])
    assert sorted(s for row in r["rows"] for s in row if s)==sorted(e["symbol"] for e in r["elements"])
    assert r["elements"][-1]["symbol"]=="Og"
    assert r["elements"][-1]["mass_g_mol"] is None

@pytest.mark.parametrize("text,counts",[("H2O",{"H":2,"O":1}),("Ca(OH)2",{"Ca":1,"O":2,"H":2}),("Al2(SO4)3",{"Al":2,"S":3,"O":12})])
def test_formula(text,counts):
    assert formula(text)==counts

@pytest.mark.parametrize("text",["2H2O","H0","Xx","H2O)","Ca(OH","Na+","()","H101",""])
def test_invalid_formula(text):
    with pytest.raises(ValueError):formula(text)

def test_mass_and_concentration():
    assert molar("H2O")["mass_g_mol"]==pytest.approx(18.015)
    assert solution("H2O","18.015","2")["concentration_mol_L"]==pytest.approx(.5)
    with pytest.raises(ValueError):molar("Og")

@pytest.mark.parametrize("left,right,expected",[
    (["H2","O2"],["H2O"],[2,1,2]),
    (["CH4","O2"],["CO2","H2O"],[1,2,1,2]),
    (["Fe","O2"],["Fe2O3"],[4,3,2]),
])
def test_balance(left,right,expected):
    r=balance(left,right)
    assert r["coefficients"]==expected and r["conserved"]
    assert not r["reaction_feasibility_verified"]

@pytest.mark.parametrize("left,right",[(["H2"],["H2O"]),(["C","O2"],["CO","CO2"]),(["H2"],["H2"])])
def test_bad_balance(left,right):
    with pytest.raises(ValueError):balance(left,right)

@pytest.mark.parametrize("name",["H2O","CO2","CH4","NH3","O2"])
def test_molecule(name):
    from collections import Counter
    r=molecule(name)
    assert Counter(a[0] for a in r["atoms"])==formula(name)
    assert all(0<=i<len(r["atoms"]) and 0<=j<len(r["atoms"]) and order in (1,2) for i,j,order in r["bonds"])

def test_chemistry_api():
    c=TestClient(create_app())
    assert len(c.get("/workspace/chemistry/elements").json()["elements"])==118
    assert c.post("/workspace/chemistry/balance",json={"reactants":["H2","O2"],"products":["H2O"]}).json()["coefficients"]==[2,1,2]
    assert c.post("/workspace/chemistry/molecule",json={"name":"unknown"}).status_code==422
    assert c.post("/workspace/chemistry/solution",json={"formula":"H2O","mass":"1","volume":"0"}).status_code==422
