import asyncio
import pytest
from super_professeur.aegis_body import BodyGuard
from super_professeur.titan_backup import backup,restore
from super_professeur.storage import Store
from super_professeur.auth import Auth,AuthError
from super_professeur.titan_benchmark import benchmark

def invoke(chunks,headers,maximum=8):
    async def run():
        out=[];received=[]
        messages=iter([{"type":"http.request","body":c,"more_body":i<len(chunks)-1} for i,c in enumerate(chunks)])
        async def receive():return next(messages)
        async def send(m):out.append(m)
        async def app(scope,receive,send):
            received.append((await receive())["body"])
            await send({"type":"http.response.start","status":200,"headers":[]})
            await send({"type":"http.response.body","body":b""})
        await BodyGuard(app,maximum)({"type":"http","method":"POST","headers":headers},receive,send)
        return out[0]["status"],received
    return asyncio.run(run())

def test_actual_body():
    assert invoke([b"ab",b"cd"],[(b"content-length",b"4")])==(200,[b"abcd"])
    assert invoke([b"123456",b"789"],[(b"content-length",b"4")])[0]==413
    assert invoke([b"ab"],[(b"content-length",b"3")])[0]==400
    assert invoke([b"a"],[])[0]==411
    assert invoke([b"a"],[(b"content-length",b"1"),(b"content-length",b"1")])[0]==400

def test_backup(tmp_path):
    s=Store(str(tmp_path/"active.sqlite"));s.initialize();a=Auth(s,3600)
    a.register("student","long-test-password")
    token=a.login("student","long-test-password")
    snap=tmp_path/"snapshot.sqlite";r=backup(s.path,snap)
    assert r["integrity_checked"] and not r["encrypted"]
    with pytest.raises(FileExistsError):backup(s.path,snap)
    dest=tmp_path/"restored.sqlite"
    with pytest.raises(ValueError):restore(snap,dest,"0"*64)
    assert not dest.exists()
    assert restore(snap,dest,r["sha256"])["sessions_revoked"]
    a2=Auth(Store(str(dest)),3600)
    with pytest.raises(AuthError):a2.resolve(token)
    assert a2.login("student","long-test-password")
    assert a.resolve(token)["username"]=="student"

def test_benchmark():
    r=benchmark(10,2)
    assert r["successful"]==10 and r["p95_ms"]>=r["p50_ms"]
    assert not r["production_load_certified"]
