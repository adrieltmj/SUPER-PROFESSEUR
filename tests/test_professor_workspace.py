import pytest
from fastapi.testclient import TestClient
from super_professeur.logos_omega_teaching_api import create_app
from super_professeur.professor_workspace_math import calculate,convert,reference

@pytest.mark.parametrize("a,op,b,expected",[("3/4","add","1/6","11/12"),("5","div","2","5/2"),("2","pow","-3","1/8"),("1,2","mul","3","18/5")])
def test_exact_arithmetic(a,op,b,expected):
    assert calculate(a,op,b)["value"]==expected

@pytest.mark.parametrize("v,a,b,expected",[("1","km","m","1000"),("1","m²","cm²","10000"),("1","L","cm³","1000"),("36","km/h","m/s","10"),("32","°F","°C","0"),("0","°C","K","5463/20"),("1","kWh","J","3600000")])
def test_exact_conversions(v,a,b,expected):
    assert convert(v,a,b)["value"]==expected

@pytest.mark.parametrize("v,a,b",[("1","kg","m"),("-1","K","°C"),("1","bad","m"),("1e100","m","cm")])
def test_invalid_conversions(v,a,b):
    with pytest.raises(ValueError):convert(v,a,b)

def test_api_boundaries():
    c=TestClient(create_app())
    assert c.get("/workspace").status_code==200
    assert "default-src 'none'" in c.get("/workspace").headers["content-security-policy"]
    assert c.get("/workspace/units").json()==reference()
    assert c.post("/workspace/calculate",json={"left":"1","operation":"div","right":"0"}).status_code==422
    assert c.post("/workspace/calculate",json={"left":"2","operation":"pow","right":"99"}).status_code==422
    assert c.post("/workspace/calculate",json={"left":"__import__('os')","operation":"add","right":"1"}).status_code==422
    assert c.post("/workspace/convert",json={"value":"1","source":"m","target":"kg"}).status_code==422
    assert c.post("/workspace/calculate",json={"left":1,"operation":"add","right":"1"}).status_code==422
    assert c.post("/workspace/execute",json={"code":"print(1)"}).status_code==404
