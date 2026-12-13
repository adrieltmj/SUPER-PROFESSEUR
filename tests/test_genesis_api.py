from fastapi.testclient import TestClient
from super_professeur.main import create_app
from super_professeur.config import Settings

def test_discovery_auth_and_exact_result(tmp_path):
    rows=[{"x":[str(x)],"y":str(2*x*x+3)} for x in range(-5,5)]
    data={"variables":1,"degree":2,"max_terms":2,"tolerance":"0",
          "observations":{"train":rows[:6],"validation":rows[6:8],"test":rows[8:]}}
    with TestClient(create_app(Settings(database=str(tmp_path/"genesis.sqlite3")))) as c:
        path="/v1/science/discovery"
        assert c.post(path,json=data).status_code==401
        p={"username":"researcher","password":"long-test-password"}
        assert c.post("/auth/register",json=p).status_code==201
        h={"Authorization":"Bearer "+c.post("/auth/login",json=p).json()["access_token"]}
        response=c.post(path,json=data,headers=h)
        assert response.status_code==200
        assert response.json()["mse"]["test"]=="0"
        assert not response.json()["eligible_for_teaching_as_fact"]
        data["observations"]["test"][0]["x"]=data["observations"]["train"][0]["x"]
        assert c.post(path,json=data,headers=h).status_code==422
