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


def test_academy_lab_and_reasoning_contract(tmp_path):
    with TestClient(create_app(Settings(database=str(tmp_path / "lab.sqlite3")))) as client:
        html = client.get("/academy").text
        for ident in ("lab-form", "lab-reproduce", "hypothesis-form", "reason-form"):
            assert f'id="{ident}"' in html
        account = {"username":"lab-test", "password":"a-long-test-password"}
        assert client.post("/auth/register", json=account).status_code == 201
        headers = {"Authorization":"Bearer " + client.post("/auth/login", json=account).json()["access_token"]}
        protocols = client.get("/v1/science/protocols", headers=headers).json()["protocols"]
        assert len(protocols) == 4
        result = client.post("/v1/science/experiments", headers=headers, json={"protocol":"kinetic-energy-v1","inputs":{"mass":"2","velocity":"3"}})
        assert result.status_code == 201
        report = result.json()
        assert report["results"]["energy_J"] == "9"
        assert not report["physical_validation"]
        reproduced = client.post("/v1/science/experiments/" + report["id"] + "/reproduce", headers=headers).json()
        assert reproduced["matches"]
        assert not reproduced["independent_verification"]
        proposal = client.post("/v1/science/proposals", headers=headers, json={"question":"La masse double-t-elle l'énergie ?", "method":"Comparer deux masses à vitesse fixe.", "experiment_id":report["id"]})
        assert proposal.status_code == 201
        assert not proposal.json()["eligible_for_teaching_as_fact"]
        assert len(client.get("/v1/science/proposals", headers=headers).json()["results"]) == 1
        reasoning = client.post("/v1/sapiens/ask", headers=headers, json={"question":"additionne 2 et 3 puis multiplie le résultat par 4"})
        assert reasoning.status_code == 200
        assert reasoning.json()["answer"] == "20"
        assert not reasoning.json()["general_intelligence_certified"]


def test_academy_charts_asset(tmp_path):
    with TestClient(create_app(Settings(database=str(tmp_path / "charts.sqlite3")))) as client:
        html = client.get("/academy").text
        assert 'id="lab-chart"' in html
        assert 'id="chart-data"' in html
        response = client.get("/academy/assets/academy-charts.js")
        assert response.status_code == 200
        assert response.headers["content-type"].startswith("text/javascript")
        assert "'unsafe-inline'" not in response.headers["content-security-policy"]


def test_academy_knowledge_map_contract(tmp_path):
    from super_professeur.knowledge import Knowledge, Document
    app = create_app(Settings(database=str(tmp_path / "map.sqlite3")))
    with TestClient(app) as client:
        assert client.get("/v1/knowledge/map").status_code == 401
        account = {"username":"map-test","password":"a-long-test-password"}
        assert client.post("/auth/register",json=account).status_code == 201
        headers = {"Authorization":"Bearer " + client.post("/auth/login",json=account).json()["access_token"]}
        Knowledge(app.state.store).add([Document("hidden-hypothesis","Unverified idea","physique","Hypothesis","https://example.org","hypothesis")])
        result = client.get("/v1/knowledge/map",headers=headers).json()
        assert result["total"] == 250
        assert len(result["nodes"]) == 120 and result["next_offset"] == 120
        tail = client.get("/v1/knowledge/map?offset=120",headers=headers).json()
        assert len(tail["nodes"]) == 120 and tail["next_offset"] == 240
        last = client.get("/v1/knowledge/map?offset=240",headers=headers).json()
        assert len(last["nodes"]) == 10 and last["next_offset"] is None
        assert len({n["id"] for page in (result,tail,last) for n in page["nodes"]}) == 250
        assert all(n["id"] != "hidden-hypothesis" for n in tail["nodes"])
        assert not result["independently_validated"]
        ids = {node["id"] for node in result["nodes"]}
        assert "hidden-hypothesis" not in ids
        assert all(e["source"] in ids and e["target"] in ids for e in result["edges"])
        first = client.get("/v1/knowledge/map?limit=40",headers=headers)
        assert first.status_code == 200
        first = first.json()
        assert len(first["nodes"]) == 40 and first["next_offset"] == 40
        second = client.get("/v1/knowledge/map?limit=40&offset=40",headers=headers).json()
        assert len(second["nodes"]) == 40 and second["next_offset"] == 80
        assert not ({n["id"] for n in first["nodes"]} & {n["id"] for n in second["nodes"]})
        assert client.get("/v1/knowledge/map?limit=121",headers=headers).status_code == 422
        assert client.get("/v1/knowledge/map?offset=-1",headers=headers).status_code == 422
        filtered = client.get("/v1/knowledge/map?domain=physique",headers=headers).json()
        assert len(filtered["nodes"]) == 18
        assert all(n["domain"] == "physique" for n in filtered["nodes"])
        concept = client.get("/v1/knowledge/concepts/physics-force",headers=headers).json()
        assert concept["document"]["sha256"]
        assert concept["related"]
        assert client.get("/v1/knowledge/concepts/hidden-hypothesis",headers=headers).status_code == 404
        assert client.get("/v1/knowledge/concepts/missing",headers=headers).status_code == 404
        assert 'id="knowledge-map"' in client.get("/academy").text


def test_academy_dialogue_contract(tmp_path):
    with TestClient(create_app(Settings(database=str(tmp_path / "dialogue.sqlite3")))) as client:
        html = client.get("/academy").text
        for ident in ("dialogue-thread", "dialogue-form", "dialogue-mode", "dialogue-reset"):
            assert f'id="{ident}"' in html
        account = {"username":"dialogue-test","password":"a-long-test-password"}
        assert client.post("/auth/register",json=account).status_code == 201
        headers = {"Authorization":"Bearer " + client.post("/auth/login",json=account).json()["access_token"]}
        response = client.post("/v1/tutor",headers=headers,json={"topic":"équations"})
        assert response.json()["status"] == "curated_reference"
        assert client.post("/v1/model/draft",headers=headers,json={"topic":"équations"}).status_code == 503
        context = client.post("/v1/sapiens/contexts",headers=headers,json={"topic":"Entretien mathématique"})
        assert context.status_code == 201
        ident = context.json()["id"]
        answer = client.post("/v1/sapiens/ask",headers=headers,json={"question":"additionne 2 et 3 puis multiplie le résultat par 4","context_id":ident})
        assert answer.json()["answer"] == "20"
        assert answer.json()["context_saved"]
        assert client.delete("/v1/sapiens/contexts/"+ident,headers=headers).status_code == 200
        assert client.get("/v1/sapiens/contexts/"+ident,headers=headers).status_code == 404


def test_academy_voice_asset_and_privacy(tmp_path):
    with TestClient(create_app(Settings(database=str(tmp_path / "voice.sqlite3")))) as client:
        response = client.get("/academy")
        assert 'id="voice-select"' in response.text
        assert 'id="voice-stop"' in response.text
        assert "microphone=()" in response.headers["permissions-policy"]
        voice = client.get("/academy/assets/academy-voice.js")
        assert voice.status_code == 200
        assert "localService===true" in voice.text
        assert "speechRecognition" not in voice.text
        assert "fetch(" not in voice.text


def test_academy_navigation_and_session_controls(tmp_path):
    with TestClient(create_app(Settings(database=str(tmp_path / "navigation.sqlite3")))) as client:
        html = client.get("/academy").text
        assert 'aria-controls="main-nav"' in html
        assert 'aria-expanded="false"' in html
        assert "<noscript>" in html
        script = client.get("/academy/assets/academy.js").text
        assert "AbortController" in script
        assert "hashchange" in script
        assert "resetDialogue(); resetMap(); resetLab();" in script
