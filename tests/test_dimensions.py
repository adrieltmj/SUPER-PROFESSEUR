import pytest
from super_professeur.sapiens_dimensions import calculate,extract_quantities
from super_professeur.sapiens import ReasoningError
from fastapi.testclient import TestClient
from super_professeur.main import create_app
from super_professeur.config import Settings

def q(v,u):return {"value":v,"unit":u}
@pytest.mark.parametrize("rows,expr,target,expected",[
([q("2","km"),q("300","m")],"N1+N2","m","2300"),
([q("72","km/h"),q("5","s")],"N1*N2","m","100"),
([q("1","h"),q("30","min")],"N1+N2","min","90"),
([q("2","kg"),q("3","m/s^2")],"N1*N2","N","6"),
([q("2","N"),q("3","m")],"N1*N2","J","6"),
([q("2","L"),q("500","mL")],"N1+N2","L","5/2"),
([q("25","%"),q("80","kg")],"N1*N2","kg","20"),
([q("2","m"),q("3","m")],"N1*N2","m^2","6"),
([q("3","cm")],"N1","m","3/100"),
([q("3","cm")],"-N1","cm","-3")])
def test_exact_units(rows,expr,target,expected):
    r=calculate(rows,expr,target)
    assert r["answer"]==expected and r["dimension_checked"] and not r["semantic_verified"]

@pytest.mark.parametrize("rows,expr,target",[
([q("2","m"),q("3","s")],"N1+N2","m"),
([q("2","m"),q("3","s")],"N1*N2","m"),
([q("2","m")],"N1+2","m"),
([q("2","m")],"N2","m"),
([q("2","C")],"N1","C"),
([q("2","m")],"N1**N1","m^2"),
([q("2","m")],"N1;N1","m"),
([q("2","m")],"1","1")])
def test_reject(rows,expr,target):
    with pytest.raises(ValueError):calculate(rows,expr,target)

def test_division_by_zero():
    assert calculate([q("2","m")],"N1/0","m")["status"]=="calculation_unresolved"

def test_extract():
    r=extract_quantities("Distance 2 km, then at three m/s for 4 s.")
    assert [(x["value"],x["unit"]) for x in r["quantities"]]==[("2","km"),("3","m/s"),("4","s")]
    assert not r["semantic_verified"]

def test_no_compound_suffix():
    assert extract_quantities("twenty one m")["quantities"]==[]
    assert extract_quantities("vingt et un m")["quantities"]==[]

def test_api(tmp_path):
    with TestClient(create_app(Settings(database=str(tmp_path/"test.sqlite3")))) as c:
        path="/v1/sapiens/dimensions/calculate"
        body={"quantities":[q("72","km/h"),q("5","s")],"expression":"N1*N2","target_unit":"m"}
        assert c.post(path,json=body).status_code==401
        creds={"username":"student","password":"long-test-password"}
        c.post("/auth/register",json=creds)
        h={"Authorization":"Bearer "+c.post("/auth/login",json=creds).json()["access_token"]}
        assert c.post(path,json=body,headers=h).json()["answer"]=="100"
        body["target_unit"]="kg"
        assert c.post(path,json=body,headers=h).status_code==422


def test_generated_dimensions():
    from super_professeur.sapiens_dimensions_benchmark import run
    r=run();assert r['passed']==r['total']==200,r['failures']
