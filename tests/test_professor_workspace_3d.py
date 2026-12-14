from collections import Counter
import math
import pytest
from fastapi.testclient import TestClient
from super_professeur.professor_workspace_3d import solid,projectile
from super_professeur.logos_omega_teaching_api import create_app

@pytest.mark.parametrize("shape,dims,counts",[
    ("box",["80","50","30"],(8,6)),
    ("cylinder",["20","30"],(64,34)),
    ("sphere",["20"],(266,288)),
])
def test_closed_mesh(shape,dims,counts):
    r=solid(shape,dims)
    vertices,faces=r["vertices"],r["faces"]
    assert (len(vertices),len(faces))==counts
    assert all(len(v)==3 and all(math.isfinite(x) for x in v) for v in vertices)
    edges=Counter()
    directed=Counter()
    for face in faces:
        assert len(face)>=3 and len(set(face))==len(face)
        assert all(0<=i<len(vertices) for i in face)
        for x,y in zip(face,face[1:]+face[:1]):
            edges[tuple(sorted((x,y)))]+=1
            directed[(x,y)]+=1
    assert set(edges.values())=={2}
    assert all(directed[(x,y)]==directed[(y,x)]==1 for x,y in edges)
    assert len(vertices)-len(edges)+len(faces)==2
    assert not r["manufacturing_approved"]

def test_exact_dimensions_and_ideal_volume():
    r=solid("box",["80","50","30"])
    assert r["volume_exact_mm3"]=="120000"
    assert [max(v[i] for v in r["vertices"])-min(v[i] for v in r["vertices"]) for i in range(3)]==[80,30,50]
    assert solid("cylinder",["20","30"])["volume_pi_factor_mm3"]=="3000"
    assert solid("sphere",["6"])["volume_pi_factor_mm3"]=="36"

@pytest.mark.parametrize("shape,dims",[("box",["1"]),("sphere",["0"]),("cylinder",["1","-2"]),("sphere",["10001"]),("bad",["1"])])
def test_invalid_solid(shape,dims):
    with pytest.raises(ValueError):solid(shape,dims)

def test_ballistic_trajectory():
    r=projectile("20","45","10")
    assert r["range_m"]==pytest.approx(40)
    assert r["peak_m"]==pytest.approx(10)
    assert r["duration_s"]==pytest.approx(2*math.sqrt(2))
    assert len(r["points"])==101 and r["points"][-1][1]==0
    assert r["approximate"] and not r["physical_experiment"]

@pytest.mark.parametrize("args",[("0","45","10"),("20","90","10"),("20","0","10"),("20","45","0")])
def test_invalid_projectile(args):
    with pytest.raises(ValueError):projectile(*args)

def test_api():
    c=TestClient(create_app())
    assert c.post("/workspace/3d/solid",json={"shape":"sphere","dimensions":["6"]}).json()["volume_pi_factor_mm3"]=="36"
    assert c.post("/workspace/3d/solid",json={"shape":"sphere","dimensions":[6]}).status_code==422
    assert c.post("/workspace/3d/solid",json={"shape":"box","dimensions":["1","2"]}).status_code==422
    assert c.post("/workspace/lab/projectile",json={"speed":"20","angle":"45","gravity":"10"}).json()["range_m"]==pytest.approx(40)
