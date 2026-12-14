import pytest
from fastapi.testclient import TestClient
from super_professeur.professor_workspace_data import analyze,import_csv,binomial
from super_professeur.logos_omega_teaching_api import create_app

def test_linear_regression():
    r=analyze([["1","3"],["2","5"],["3","7"],["4","9"],["5","11"]])
    assert r["x"]["mean"]==3
    assert r["y"]["median"]==7
    assert r["y"]["sample_variance"]==10
    assert r["y"]["type_a_standard_uncertainty"]==pytest.approx(2**.5)
    assert r["regression"]["slope"]==2
    assert r["regression"]["intercept"]==1
    assert r["regression"]["r_squared"]==1
    assert sum(b["count"] for b in r["histogram"])==5

@pytest.mark.parametrize("value,expected",[("=X+2",5),("=X-2",1),("=X*2",6),("=X/2",1.5)])
def test_formula(value,expected):
    assert analyze([["3",value]])["points"]==[[3,expected]]

def test_degenerate_data():
    r=analyze([["1","3"]])
    assert r["regression"] is None and r["y"]["sample_variance"] is None
    assert analyze([["1","2"],["2","2"]])["regression"]["correlation"] is None
    assert analyze([["1","4"],["2","2"]])["regression"]["correlation"]==-1

@pytest.mark.parametrize("rows",[[],[["1","=X/0"]],[["1","=SUM(X)"]],[["1","=X*1000000000"],["2","=X*1000000000"]],[["1","nan"]],[["1"]],[["1","2"]]*201,[["1","1/1000000001"]]])
def test_invalid(rows):
    with pytest.raises((ValueError,ZeroDivisionError)):analyze(rows)

def test_csv():
    assert import_csv("X,Y\n1,2\n3,=X*2\n")["rows"]==[["1","2"],["3","=X*2"]]

@pytest.mark.parametrize("text",["a,b\n1,2","X,Y\n1,=cmd","X,Y\n1,2,3","X,Y\n","X,Y\n"+("1,2\n"*201)])
def test_bad_csv(text):
    with pytest.raises(ValueError):import_csv(text)

@pytest.mark.parametrize("n,p",[(1,"0"),(5,"1"),(10,"1/2"),(100,"1/3")])
def test_distribution(n,p):
    r=binomial(n,p)
    assert r["normalized_exactly"]
    assert len(r["points"])==n+1
    assert sum(v for _,v in r["points"])==pytest.approx(1)
    assert sum(k*v for k,v in r["points"])==pytest.approx(r["mean"])

@pytest.mark.parametrize("n,p",[(0,"1/2"),(101,"1/2"),(3,"2"),(3,"-1/2")])
def test_invalid_distribution(n,p):
    with pytest.raises(ValueError):binomial(n,p)

def test_api():
    c=TestClient(create_app())
    assert c.post("/workspace/data/analyze",json={"rows":[["1","2"]]}).status_code==200
    assert c.post("/workspace/data/analyze",json={"rows":[[1,"2"]]}).status_code==422
    assert c.post("/workspace/data/csv",json={"text":"X,Y\n1,2"}).status_code==200
    assert c.post("/workspace/data/binomial",json={"trials":10,"probability":"1/2"}).json()["mean"]==5
