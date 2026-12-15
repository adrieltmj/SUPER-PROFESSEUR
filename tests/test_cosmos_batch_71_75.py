import pytest
from super_professeur.cosmos_chemistry import composition
from super_professeur.cosmos_design import drawing,solid,mesh
from super_professeur.cosmos_multiphysics import expansion

def test_composition():
    r=composition([{"id":"a","mass_g":"10","molar_mass_g_mol":"10"},{"id":"b","mass_g":"20","molar_mass_g_mol":"20"}])
    assert r["components"][0]["mass_fraction"]=="1/3"
    assert r["components"][0]["mole_fraction"]=="1/2"
    assert r["fraction_sums_verified"]
    with pytest.raises(ValueError):composition([])

def test_design():
    r=drawing("100","50","20")
    assert r["views"][1]["height"]=="50"
    assert r["svg"].startswith("<svg")
    r=solid("100","50","20","1000")
    assert r["mass_kg"]=="1/10" and r["volume_mm3"]=="100000"
    with pytest.raises(ValueError):solid("0","50","20","1000")

def test_mesh():
    r=mesh("100","50","20",24)
    assert len(r["vertices_mm"])==8 and len(r["triangles"])==12
    assert r["signed_volume_mm3"]=="100000"
    assert len(r["animation"]["keyframes"])==24
    assert r["closed_oriented_mesh_verified"]

def test_expansion():
    r=expansion("1000","100","1","20",[
        {"id":"a","alpha_per_K":"1/100000","cost":"10"},
        {"id":"b","alpha_per_K":"1/50000","cost":"5"}])
    assert r["selected"]=="a" and r["candidates"][0]["expansion_mm"]=="1"
    assert not r["physical_validation"]


def test_api(tmp_path):
    from fastapi.testclient import TestClient
    from super_professeur.main import create_app
    from super_professeur.config import Settings
    with TestClient(create_app(Settings(database=str(tmp_path/"api.db")))) as c:
        path="/v3/cosmos/design/mesh";data={"length":"10","width":"20","height":"30","frames":12}
        assert c.post(path,json=data).status_code==401
        u={"username":"student","password":"long-test-password"}
        c.post("/auth/register",json=u)
        h={"Authorization":"Bearer "+c.post("/auth/login",json=u).json()["access_token"]}
        r=c.post(path,json=data,headers=h)
        assert r.status_code==200 and r.json()["signed_volume_mm3"]=="6000"
        assert c.post(path,json=data|{"frames":True},headers=h).status_code==422
