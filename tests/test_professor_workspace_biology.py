import pytest
from fractions import Fraction
from fastapi.testclient import TestClient
from super_professeur.professor_workspace_biology import cell,cross,reference
from super_professeur.logos_omega_teaching_api import create_app

@pytest.mark.parametrize("kind,count",[("animal",6),("plant",9)])
def test_cell(kind,count):
    r=cell(kind)
    assert len(r["organelles"])==count and r["schematic"] and not r["scale_certified"]
    ids={o["id"] for o in r["organelles"]}
    assert ("chloroplast" in ids)==(kind=="plant")
    assert ("wall" in ids)==(kind=="plant")

@pytest.mark.parametrize("p1,p2,expected",[
    ("AA","AA",("1","0","0")),("AA","Aa",("1/2","1/2","0")),
    ("AA","aa",("0","1","0")),("Aa","AA",("1/2","1/2","0")),
    ("Aa","Aa",("1/4","1/2","1/4")),("Aa","aa",("0","1/2","1/2")),
    ("aa","AA",("0","1","0")),("aa","Aa",("0","1/2","1/2")),("aa","aa",("0","0","1")),
])
def test_cross(p1,p2,expected):
    r=cross(p1,p2)
    assert tuple(r["genotype_probabilities"].values())==expected
    assert sum(map(Fraction,expected))==1
    assert Fraction(r["phenotype_probabilities"]["recessive"])==Fraction(expected[2])
    assert not r["clinical_prediction"]

def test_reference():
    r=reference()
    assert len(r["mitosis"])==6
    assert r["mitosis"][2]["name"]=="Métaphase"
    assert r["mitosis"][-1]["name"]=="Cytocinèse"
    assert len(r["dna"]["strand"])==len(r["dna"]["complement"])==12
    assert all((a,b) in {("A","T"),("T","A"),("C","G"),("G","C")} for a,b in zip(r["dna"]["strand"],r["dna"]["complement"]))
    assert not r["dna"]["biological_function_known"]

@pytest.mark.parametrize("p1,p2",[("AB","aa"),("aA","AA"),("","aa")])
def test_bad_cross(p1,p2):
    with pytest.raises(ValueError):cross(p1,p2)

def test_bad_cell():
    with pytest.raises(ValueError):cell("bacteria")

def test_api():
    c=TestClient(create_app())
    assert c.post("/workspace/biology/cross",json={"parent1":"Aa","parent2":"Aa"}).json()["phenotype_probabilities"]["dominant"]=="3/4"
    assert c.post("/workspace/biology/cross",json={"parent1":"AB","parent2":"aa"}).status_code==422
    assert c.post("/workspace/biology/cell",json={"kind":"plant"}).status_code==200
    assert c.post("/workspace/biology/cell",json={"kind":"unknown"}).status_code==422
    assert c.get("/workspace/biology/reference").status_code==200
