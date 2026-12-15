import pytest
from fractions import Fraction as F
from super_professeur.cosmos_cad import tube
from super_professeur.cosmos_thermoelastic import compare
from super_professeur.cosmos_reference import qualify
from super_professeur.main import create_app
from super_professeur.config import Settings
from fastapi.testclient import TestClient

def test_tube():
    r=tube("10","8","20","1","1000",8)
    assert r["volume_mm3"]=="640" and r["surface_mm2"]=="1344"
    assert r["mass_kg"]=="2/3125"
    assert len(r["vertices_mm"])==16 and len(r["triangles"])==32
    assert r["mesh_volume_verified"] and r["closed_oriented_boundary_verified"]
    assert len([l for l in r["obj_text"].splitlines() if l.startswith("f ")])==32
    assert len(r["animation"]["keyframes"])==8
    assert r["drawing_svg"].startswith("<svg")
    with pytest.raises(ValueError):tube("10","8","20","4","1000")
    assert tube("5/2","3","4","1/4","1000")["mesh_surface_verified"]

def test_thermoelastic():
    r=compare("100","10","50","200","10",[{"id":"a","alpha_per_K":"1/100000","young_mpa":"200000","cost":"5"}])
    a=r["candidates"][0]
    assert a["restrained_stress_mpa"]=="-100" and a["axial_force_N"]=="-1000"
    assert a["free_expansion_mm"]=="1/20" and F(a["elastic_energy_J"])==F(1,40)
    assert r["selected"]=="a" and not r["industrial_safety_certified"]

def test_reference():
    r=qualify()
    assert r["passed"]==r["total"]==9
    assert not r["independent_reference_validation"]

def test_api(tmp_path):
    with TestClient(create_app(Settings(database=str(tmp_path/"db.sqlite")))) as c:
        path="/v3/cosmos/design/tube"
        body={"length":"10","width":"8","height":"20","wall":"1","density":"1000","frames":8}
        assert c.post(path,json=body).status_code==401
        u={"username":"student","password":"long-test-password"}
        assert c.post("/auth/register",json=u).status_code==201
        h={"Authorization":"Bearer "+c.post("/auth/login",json=u).json()["access_token"]}
        r=c.post(path,json=body,headers=h)
        assert r.status_code==200 and r.json()["mesh_volume_verified"]
        assert c.get("/v3/cosmos/qualification/reference",headers=h).json()["passed"]==9
