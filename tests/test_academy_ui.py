"""Contract and security checks for the Academy UI."""
from fastapi.testclient import TestClient
from super_professeur.config import Settings
from super_professeur.main import create_app


def test_academy_assets(tmp_path):
    with TestClient(create_app(Settings(database=str(tmp_path / "academy.sqlite3")))) as client:
        for path in ("/", "/academy"):
            response = client.get(path)
            assert response.status_code == 200
            assert "Académie des connaissances" in response.text
            assert 'lang="fr"' in response.text
            assert "/academy/assets/academy.css" in response.text
            assert "/academy/assets/academy.js" in response.text
            assert "script-src 'self'" in response.headers["content-security-policy"]
            assert "frame-ancestors 'none'" in response.headers["content-security-policy"]
            assert "'unsafe-inline'" not in response.headers["content-security-policy"]
            assert response.headers["cache-control"] == "no-store"
        css = client.get("/academy/assets/academy.css")
        script = client.get("/academy/assets/academy.js")
        assert css.status_code == script.status_code == 200
        assert css.headers["content-type"].startswith("text/css")
        assert script.headers["content-type"].startswith("text/javascript")
        assert "innerHTML" not in script.text
        assert "localStorage" not in script.text
        assert "sessionStorage" not in script.text
        assert client.get("/academy/assets/unknown").status_code == 404


def test_academy_api_contract(tmp_path):
    with TestClient(create_app(Settings(database=str(tmp_path / "academy.sqlite3")))) as client:
        assert client.post("/v1/tutor", json={"topic":"équations"}).status_code == 401
        account = {"username":"academy-test", "password":"a-long-test-password"}
        assert client.post("/auth/register", json=account).status_code == 201
        response = client.post("/auth/login", json=account)
        assert response.status_code == 200
        headers = {"Authorization":"Bearer " + response.json()["access_token"]}
        tutor = client.post("/v1/tutor", json={"topic":"équations"}, headers=headers)
        assert tutor.status_code == 200
        assert tutor.json()["status"] == "curated_reference"
        assert tutor.json()["references"]
        assert client.get("/v1/knowledge/search?q=physique", headers=headers).status_code == 200
        plan = client.post("/v1/research/plan", json={"topic":"énergie"}, headers=headers)
        assert plan.status_code == 200
        assert not plan.json()["discovery"]
        assert client.get("/lessons").status_code == 200
        attempt = client.post("/me/lessons/math-equations/attempts", json={"response":"4"}, headers=headers)
        assert attempt.json()["correct"]
        assert client.get("/me/progress", headers=headers).status_code == 200
        assert client.post("/auth/logout", headers=headers).status_code == 200
        assert client.get("/me/progress", headers=headers).status_code == 401
