from fastapi.testclient import TestClient
from super_professeur.main import create_app
from super_professeur.config import Settings
from super_professeur.omega_integration import execute

def test_integrated_plan():
    r=execute([{"id":"integral","tool":"calculus","inputs":{"coefficients":["0","0","1"],"lower":"0","upper":"3","at":"2"}},
               {"id":"double","tool":"arithmetic","inputs":{"operation":"multiply","a":{"$ref":"integral.definite_integral"},"b":"2"}}],
               owner=None,documents=None,review=None,athena=None)
    assert r["status"]=="completed" and r["trace"][-1]["result"]["result"]=="18"

def test_workbench(tmp_path):
    with TestClient(create_app(Settings(database=str(tmp_path/"app.sqlite")))) as c:
        r=c.get("/atelier")
        assert r.status_code==200 and "SUPER PROFESSEUR" in r.text
        assert "frame-ancestors 'none'" in r.headers["content-security-policy"]
        assert c.get("/atelier/style.css").status_code==200
        assert c.get("/atelier/app.js").status_code==200
        assert "localStorage" not in c.get("/atelier/app.js").text
        assert c.post("/v3/omega/execute",json={"steps":[]}).status_code==401
        u={"username":"student","password":"long-test-password"}
        c.post("/auth/register",json=u)
        h={"Authorization":"Bearer "+c.post("/auth/login",json=u).json()["access_token"]}
        r=c.post("/v3/omega/execute",json={"steps":[{"id":"a","tool":"solid","inputs":{"length":"10","width":"20","height":"30","density":"1000"}}]},headers=h)
        assert r.status_code==200 and r.json()["trace"][0]["result"]["volume_mm3"]=="6000"
