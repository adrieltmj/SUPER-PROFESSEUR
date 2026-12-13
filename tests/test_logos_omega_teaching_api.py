from fastapi.testclient import TestClient
from super_professeur.logos_omega_teaching_api import create_app,_bank

client=TestClient(create_app())

def test_local_health_and_scoped_question():
    h=client.get("/health").json()
    assert h["status"]=="ready" and not h["neural_available"]
    r=client.post("/question",json={"question":"Solve 3x + 2 = 11.","language":"en"})
    assert r.status_code==200
    assert r.json()["answer"]=="3"
    assert r.json()["status"]=="verified_calculation"
    assert not r.json()["neural_used"]
    assert client.post("/question",json={"question":"What is photosynthesis?","language":"en"}).json()["status"]=="abstained"

def test_practice_retry_and_explicit_solution():
    r=client.post("/lesson",json={"query":"energy of motion","language":"en","level":2,"examples":2})
    assert r.status_code==200
    data=r.json()
    assert data["status"]=="lesson" and len(data["lessons"])==2
    lesson=data["lessons"][0]
    assert "expected" not in lesson and "chosen" not in lesson
    request={"lesson_id":lesson["id"],"answer":"0 J"}
    wrong=client.post("/review",json=request).json()
    assert not wrong["correct"] and not wrong["solution_revealed"]
    assert "expected" not in wrong and "worked_solution" not in wrong
    right=client.post("/review",json={**request,"answer":_bank()[lesson["id"]]["expected"]}).json()
    assert right["correct"]
    revealed=client.post("/review",json={**request,"reveal_solution":True}).json()
    assert revealed["solution_revealed"] and "worked_solution" in revealed
    assert not revealed["external_validation"]

def test_multistep_api_and_schema():
    p={"inputs":{"a":{"value":4,"unit":"m"},"b":{"value":3,"unit":"m"}},"steps":[{"id":"area","op":"mul","args":["a","b"]}],"output":"area"}
    r=client.post("/composition",json=p)
    assert r.status_code==200 and r.json()["value"]=="12" and r.json()["unit"]=="m²"
    p["inputs"]["b"]["unit"]="s";p["steps"][0]["op"]="add"
    assert client.post("/composition",json=p).status_code==422
    assert client.post("/question",json={"question":"x","allow_unverified":True}).status_code==422
    assert client.post("/lesson",json={"query":"mean","level":99}).status_code==422
    assert client.post("/review",json={"lesson_id":"0"*64,"answer":"1"}).status_code==404
