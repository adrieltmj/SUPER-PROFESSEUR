import asyncio
import json
import pytest
from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from fastapi.testclient import TestClient
from pydantic import BaseModel
from super_professeur.sapiens_v7_security import RequestGuard, redacted_validation_error


def exercise(headers, chunks, method='POST', timeout=1):
    sent=[]; called=[]
    async def app(scope, receive, send):
        message=await receive();called.append(message['body'])
        await send({'type':'http.response.start','status':200,'headers':[(b'content-security-policy',b"default-src 'none'")]})
        await send({'type':'http.response.body','body':b'ok'})
    async def run():
        it=iter(chunks)
        async def receive():
            msg=next(it,None)
            if msg is None:
                await asyncio.sleep(2)
                return {'type':'http.disconnect'}
            return msg
        async def send(message):sent.append(message)
        await RequestGuard(app,1024,timeout)({'type':'http','method':method,'headers':headers},receive,send)
    asyncio.run(run())
    return sent,called


def chunk(data,more=False):return {'type':'http.request','body':data,'more_body':more}


@pytest.mark.parametrize('headers,chunks,method,status',[
    ([(b'content-length',b'1')],[chunk(b'x'*1025)],'POST',413),
    ([(b'content-length',b'2')],[chunk(b'x')],'POST',400),
    ([(b'content-length',b'1'),(b'content-length',b'1')],[],'POST',400),
    ([(b'content-length',b'1'),(b'transfer-encoding',b'chunked')],[],'POST',400),
    ([(b'content-length',b'-1')],[],'POST',400),
    ([(b'content-length',b'1025')],[],'POST',413),
    ([],[],'POST',411),
    ([],[chunk(b'x'*1025)],'DELETE',413),
    ([(b'content-length',b'0')],[chunk(b'',True)]*1024,'POST',413),
])
def test_rejected_before_dispatch(headers,chunks,method,status):
    sent,called=exercise(headers,chunks,method)
    assert sent[0]['status']==status and not called
    assert dict(sent[0]['headers'])[b'cache-control']==b'no-store'


def test_replay_and_security_headers():
    sent,called=exercise([(b'content-length',b'4')],[chunk(b'ab',True),chunk(b'cd')])
    assert called==[b'abcd'] and sent[0]['status']==200
    h=dict(sent[0]['headers']);assert h[b'content-security-policy']==b"default-src 'none'"
    assert h[b'x-frame-options']==b'DENY'


def test_timeout_and_disconnect():
    sent,called=exercise([(b'content-length',b'1')],[],timeout=.01)
    assert sent[0]['status']==408 and not called
    sent,called=exercise([], [{'type':'http.disconnect'}], 'GET')
    assert not sent and not called


def test_fastapi_validation_redacted():
    app=FastAPI();app.add_middleware(RequestGuard,max_bytes=1024)
    app.add_exception_handler(RequestValidationError,redacted_validation_error)
    class Credentials(BaseModel):
        password:int
    @app.post('/login')
    def login(data:Credentials):return {'ok':True}
    r=TestClient(app).post('/login',json={'password':'secret-fixture'})
    assert r.status_code==422 and 'secret-fixture' not in r.text
    assert r.json()=={'detail':'Invalid request data'}
    assert TestClient(app).post('/login',json={'password':1}).status_code==200
