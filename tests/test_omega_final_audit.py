import asyncio
from fastapi.testclient import TestClient
from super_professeur.aegis_body import BodyGuard
from super_professeur.main import create_app
from super_professeur.config import Settings

def test_slow_body_deadline():
    async def run():
        responses=[]
        async def receive():
            await asyncio.sleep(0.2)
            return {"type":"http.request","body":b"x"}
        async def send(value):responses.append(value)
        async def app(scope,receive,send):raise AssertionError("Slow body reached app")
        await BodyGuard(app,1024,timeout=0.01)({"type":"http","method":"POST","headers":[(b"content-length",b"1")]},receive,send)
        assert responses[0]["status"]==408
    asyncio.run(run())

def test_api_body_guard(tmp_path):
    with TestClient(create_app(Settings(database=str(tmp_path/"audit.sqlite"),max_request_bytes=1024))) as c:
        r=c.post("/auth/login",content=b"x"*1025,headers={"Content-Type":"application/json"})
        assert r.status_code==413 and r.headers["cache-control"]=="no-store"
        r=c.post("/auth/login",content=b"{}",headers={"Content-Length":"3","Content-Type":"application/json"})
        assert r.status_code==400
        assert c.get("/ready").status_code==200

def test_ui_guard(tmp_path):
    with TestClient(create_app(Settings(database=str(tmp_path/"audit.sqlite")))) as c:
        r=c.get("/atelier/app.js")
        assert r.status_code==200 and "if(busy||token)return" in r.text
        assert "if(busy||!token)return" in r.text
        assert "session(null);example();lock(false)" in r.text
