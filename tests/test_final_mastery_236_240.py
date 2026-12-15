import pytest
from fastapi.testclient import TestClient
from super_professeur.cosmos_extreme import polynomial_product,kinetics,stepped_prism
from super_professeur.config import Settings
from super_professeur.main import create_app

def test_product():
    r=polynomial_product(["1","1"],["1","-1"],"0","1")
    assert r["product_coefficients"]==["1","0","-1"]
    assert r["definite_integral"]=="2/3" and r["primitive_derivative_verified"]
    with pytest.raises(ValueError):polynomial_product(["1"],["1"],"2","1")

def test_kinetics():
    r=kinetics("2","1","3","0","1",16)
    assert r["equilibrium_a_mol"]=="1"
    assert r["fine_max_error_mol"]<r["coarse_max_error_mol"]
    assert r["max_amount_balance_error_mol"]<1e-12
    assert r["samples"][-1]["a_mol"]==pytest.approx(1.099574,abs=1e-5)
    assert not r["physical_validation"]
    with pytest.raises(ValueError):kinetics("100","100","1","0","10",8)

def test_geometry():
    r=stepped_prism("4","3","2","1","5","1000",8)
    assert r["profile_area_mm2"]=="8" and r["volume_mm3"]=="40"
    assert r["surface_mm2"]=="86" and r["mass_kg"]=="1/25000"
    assert len(r["vertices_mm"])==12 and len(r["triangles"])==20
    assert r["closed_oriented_mesh_verified"] and len(r["animation"]["keyframes"])==8
    assert "<svg" in r["drawing_svg"] and not r["renderer_included"]
    with pytest.raises(ValueError):stepped_prism("4","3","4","1","5","1000")

def test_api(tmp_path):
    with TestClient(create_app(Settings(database=str(tmp_path/"db.sqlite")))) as c:
        root="/v3/cosmos/extreme"
        body={"left":["1","1"],"right":["1","-1"],"lower":"0","upper":"1"}
        assert c.post(root+"/product-integral",json=body).status_code==401
        u={"username":"student","password":"long-test-password"}
        assert c.post("/auth/register",json=u).status_code==201
        h={"Authorization":"Bearer "+c.post("/auth/login",json=u).json()["access_token"]}
        assert c.post(root+"/product-integral",json=body,headers=h).json()["definite_integral"]=="2/3"
        assert c.post(root+"/kinetics",json={"forward":"2","reverse":"1","initial_a":"3","initial_b":"0","duration":"1"},headers=h).status_code==200
        assert c.post(root+"/stepped-prism",json={"length":"4","height":"3","step_length":"2","step_height":"1","depth":"5","density":"1000"},headers=h).status_code==200
