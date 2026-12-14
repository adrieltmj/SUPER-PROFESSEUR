from fractions import Fraction
import pytest
from fastapi.testclient import TestClient
from super_professeur.professor_scientific_lab import motion,resistor,block
from super_professeur.logos_omega_teaching_api import create_app

def test_motion_exact_and_graph():
    r=motion("2","0","3","4")
    assert (r["displacement_m"],r["final_velocity_m_s"],r["net_force_N"])==("24","12","6")
    assert r["final_energy_J"]==r["net_work_J"]=="144"
    assert len(r["points"])==101 and r["points"][0]==[0,0] and r["points"][-1]==[4,24]
    assert r["work_energy_identity"] and not r["physical_experiment"]

def test_motion_signed_acceleration():
    r=motion("2","4","-3","2")
    assert r["displacement_m"]=="2" and r["final_velocity_m_s"]=="-2"
    assert r["net_work_J"]=="-12"
    assert Fraction(r["final_energy_J"])-Fraction(r["initial_energy_J"])==Fraction(r["net_work_J"])

@pytest.mark.parametrize("args",[("0","0","1","1"),("1","0","1","0"),("1","0","10001","1"),("1","bad","1","1")])
def test_motion_invalid(args):
    with pytest.raises(ValueError):motion(*args)

def test_resistor_exact():
    r=resistor("12","6","10")
    assert (r["current_A"],r["power_W"],r["energy_J"])==("2","24","240")
    assert resistor("-3","2","1")["power_W"]=="9/2"

@pytest.mark.parametrize("args",[("1","0","1"),("1","-2","1"),("1","2","-1")])
def test_resistor_invalid(args):
    with pytest.raises(ValueError):resistor(*args)

def test_block_orthographic_dimensions():
    r=block("80","50","30")
    assert r["volume_mm3"]=="120000" and r["surface_mm2"]=="15800"
    assert [v["size"] for v in r["views"]]==[[80,30],[80,50],[50,30]]
    assert not r["manufacturing_approved"] and not r["print_scale_certified"]

def test_block_fractional_dimensions():
    r=block("1/2","2","3")
    assert r["volume_mm3"]=="3" and r["surface_mm2"]=="17"

@pytest.mark.parametrize("args",[("0","1","1"),("1","-1","1"),("1","1","10001")])
def test_block_invalid(args):
    with pytest.raises(ValueError):block(*args)

def test_lab_routes_and_strict_inputs():
    c=TestClient(create_app())
    assert c.post("/workspace/lab/motion",json={"mass":"2","velocity":"0","acceleration":"3","duration":"4"}).json()["displacement_m"]=="24"
    assert c.post("/workspace/lab/resistor",json={"voltage":"12","resistance":"0","duration":"1"}).status_code==422
    assert c.post("/workspace/drawing/block",json={"length":80,"width":"50","height":"30"}).status_code==422
    assert c.post("/workspace/drawing/block",json={"length":"80","width":"50","height":"30","extra":True}).status_code==422
