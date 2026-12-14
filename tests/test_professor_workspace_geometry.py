import math
import pytest
from fastapi.testclient import TestClient
from super_professeur.professor_workspace_geometry import plot,triangle,circle
from super_professeur.logos_omega_teaching_api import create_app

@pytest.mark.parametrize("family,expected",[("linear",1),("quadratic",1),("cubic",1),("sin",0),("cos",1),("abs",1),("reciprocal",1)])
def test_plot_families(family,expected):
    r=plot(family,"1","0","0","-2","2")
    assert r["samples"]==401 and r["approximate"]
    p=next(p for p in r["points"] if p is not None and p[0]==1)
    assert p[1]==pytest.approx(expected)
    assert all(p is None or all(math.isfinite(v) for v in p) for p in r["points"])

def test_reciprocal_breaks_unsampled_pole():
    p=plot("reciprocal","1","1/333","0","-1","1")["points"]
    assert any(p[i] is None and p[i-1][0]<1/333<p[i+1][0] for i in range(1,len(p)-1) if p[i] is None and p[i-1] and p[i+1])

@pytest.mark.parametrize("args",[("bad","1","0","0","-1","1"),("linear","1","0","0","1","1"),("linear","10001","0","0","0","1"),("linear","1","0","0","0","1/10000000")])
def test_invalid_plot(args):
    with pytest.raises(ValueError):plot(*args)

def test_triangle_exact_area_and_measurements():
    r=triangle("0","0","3","0","0","4")
    assert r["area_exact"]=="6"
    assert r["squared_lengths"]==["25","16","9"]
    assert r["lengths"]==[5,4,3] and r["perimeter"]==12
    assert r["angles_deg"][0]==pytest.approx(90)
    assert sum(r["angles_deg"])==pytest.approx(180)

def test_triangle_fractional_coordinates():
    r=triangle("0","0","1/2","0","0","1/3")
    assert r["area_exact"]=="1/12"

def test_degenerate_triangle():
    with pytest.raises(ValueError):triangle("0","0","1","1","2","2")

def test_circle_exact_pi_factors():
    r=circle("1","2","3/2")
    assert r["area_pi_factor"]=="9/4" and r["circumference_pi_factor"]=="3"
    assert r["area"]==pytest.approx(9*math.pi/4)
    with pytest.raises(ValueError):circle("0","0","0")

def test_geometry_api():
    client=TestClient(create_app())
    assert client.post("/workspace/triangle",json={"ax":"0","ay":"0","bx":"3","by":"0","cx":"0","cy":"4"}).json()["area_exact"]=="6"
    assert client.post("/workspace/circle",json={"x":"0","y":"0","radius":"-1"}).status_code==422
    assert client.post("/workspace/plot",json={"family":"__import__","a":"1","b":"0","c":"0","xmin":"-2","xmax":"2"}).status_code==422
    assert client.post("/workspace/plot",json={"family":"linear","a":1,"b":"0","c":"0","xmin":"-2","xmax":"2"}).status_code==422
