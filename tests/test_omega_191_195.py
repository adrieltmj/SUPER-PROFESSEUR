import pytest
from fastapi.testclient import TestClient
from super_professeur.main import create_app
from super_professeur.config import Settings
from super_professeur.omega_workspace import spreadsheet

def test_sheet():
    r=spreadsheet([["2","3","=A1*B1"],["=SUM(A1:B1)","=MEAN(A1:B1)","=C1/A1"]])
    assert r["values"]==[["2","3","6"],["5","5/2","3"]]
    for grid in ([["=A1"]],[["=A2"]],[["1","0","=A1/B1"]],[["=IMPORT(1)"]]):
        with pytest.raises(ValueError):spreadsheet(grid)

def test_workspace(tmp_path):
    with TestClient(create_app(Settings(database=str(tmp_path/"db.sqlite")))) as c:
        root="/v3/omega/workspace";path=root+"/projects"
        assert c.get(path).status_code==401
        def user(name):
            u={"username":name,"password":"long-test-password"}
            assert c.post("/auth/register",json=u).status_code==201
            return {"Authorization":"Bearer "+c.post("/auth/login",json=u).json()["access_token"]}
        a,b=user("student"),user("other")
        data={"title":"Notes","kind":"code","content":"<script>not executed</script>"}
        r=c.post(path,json=data,headers=a)
        assert r.status_code==201
        p=r.json();uri=path+"/"+p["id"]
        assert c.get(uri,headers=b).status_code==404
        assert c.get(path,headers=b).json()["projects"]==[]
        assert "content" not in c.get(path,headers=a).json()["projects"][0]
        r=c.put(uri,json=data|{"content":"new","expected_sha256":p["sha256"]},headers=a)
        assert r.status_code==200 and r.json()["revision"]==2
        assert c.put(uri,json=data|{"expected_sha256":p["sha256"]},headers=a).status_code==409
        assert c.post(uri+"/delete",json={"expected_sha256":p["sha256"]},headers=a).status_code==409
        assert c.post(uri+"/delete",json={"expected_sha256":r.json()["sha256"]},headers=a).status_code==200
        assert c.get(uri,headers=a).status_code==404
        assert c.post(root+"/spreadsheet",json={"grid":[["2","3","=A1+B1"]]},headers=a).json()["values"]==[["2","3","5"]]
