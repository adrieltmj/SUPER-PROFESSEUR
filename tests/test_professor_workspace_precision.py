import math
import pytest
from fastapi.testclient import TestClient
from super_professeur.professor_workspace_precision import tube,optics
from super_professeur.logos_omega_teaching_api import create_app

def test_tube_exact():
    r=tube("60","40","100")
    assert r["wall_mm"]=="10"
    assert r["area_pi_factor_mm2"]=="500"
    assert r["volume_pi_factor_mm3"]=="50000"
    assert r["surface_pi_factor_mm2"]=="11000"
    assert not r["manufacturing_approved"]

def test_fractional_tube():
    r=tube("3/2","1/2","2")
    assert r["wall_mm"]=="1/2"
    assert r["volume_pi_factor_mm3"]=="1"

@pytest.mark.parametrize("args",[("1","1","2"),("1","2","2"),("2","0","2"),("2","1","0"),("10001","1","2")])
def test_invalid_tube(args):
    with pytest.raises(ValueError):tube(*args)

@pytest.mark.parametrize("a,b,i",[(1,1.5,30),(1.5,1,30),(1.5,1.5,45),(1,1.5,0)])
def test_snell(a,b,i):
    r=optics(str(a),str(b),str(i))
    assert r["reflection_deg"]==i
    assert a*math.sin(math.radians(i))==pytest.approx(b*math.sin(math.radians(r["refraction_deg"])))
    assert not r["total_internal_reflection"]

def test_total_internal_reflection():
    r=optics("1.5","1","60")
    assert r["total_internal_reflection"] and r["refraction_deg"] is None
    assert r["critical_deg"]==pytest.approx(41.8103148958)

@pytest.mark.parametrize("args",[("0","1","30"),("1","11","30"),("1","1","90"),("1","1","-1")])
def test_invalid_optics(args):
    with pytest.raises(ValueError):optics(*args)

def test_precision_api():
    c=TestClient(create_app())
    assert c.post("/workspace/drawing/tube",json={"outer":"60","inner":"40","length":"100"}).json()["wall_mm"]=="10"
    assert c.post("/workspace/drawing/tube",json={"outer":60,"inner":"40","length":"100"}).status_code==422
    assert c.post("/workspace/lab/optics",json={"n1":"1.5","n2":"1","incidence":"60"}).json()["total_internal_reflection"]
    assert c.post("/workspace/lab/optics",json={"n1":"1","n2":"1","incidence":"90"}).status_code==422
