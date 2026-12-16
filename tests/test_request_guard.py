import asyncio
import pytest
from fastapi import FastAPI, Request
from fastapi.testclient import TestClient
from super_professeur.request_guard import RequestBodyGuard


def probe(headers, messages, method='POST', limit=8):
    called, sent = [], []
    async def app(scope, receive, send):
        called.append(await receive())
    async def receive():
        return messages.pop(0)
    async def send(message):
        sent.append(message)
    scope = dict(type='http', method=method, headers=headers)
    asyncio.run(RequestBodyGuard(app, limit)(scope, receive, send))
    return called, sent


def msg(body=b'', more=False):
    return dict(type='http.request', body=body, more_body=more)


def status(sent):
    return sent[0]['status']


@pytest.mark.parametrize('headers,messages,expected', [
    ([], [], 411),
    ([(b'content-length', b'9')], [], 413),
    ([(b'content-length', b'-1')], [], 400),
    ([(b'content-length', b'')], [], 400),
    ([(b'content-length', b'1'), (b'content-length', b'1')], [], 400),
    ([(b'content-length', b'1')], [msg(b'123456789')], 413),
    ([(b'content-length', b'8')], [msg(b'1234', True), msg(b'56789')], 413),
    ([(b'content-length', b'2')], [msg(b'123')], 400),
    ([(b'content-length', b'3')], [msg(b'12')], 400),
])
def test_reject(headers, messages, expected):
    called, sent = probe(headers, messages)
    assert not called and status(sent) == expected
    assert dict(sent[0]['headers'])[b'cache-control'] == b'no-store'


def test_chunked_replay():
    called, sent = probe([(b'content-length', b'8')], [msg(b'1234', True), msg(b'5678')])
    assert called == [msg(b'12345678')] and not sent


def test_disconnect():
    assert probe([(b'content-length', b'2')], [msg(b'1', True), {'type': 'http.disconnect'}]) == ([], [])


def test_get_empty():
    called, sent = probe([], [msg()], method='GET')
    assert called == [msg()] and not sent


def test_get_unframed_body():
    called, sent = probe([], [msg(b'1')], method='GET')
    assert not called and status(sent) == 400


def test_fastapi():
    app = FastAPI()
    app.add_middleware(RequestBodyGuard, max_bytes=16)
    @app.post('/echo')
    async def echo(request: Request):
        return {'length': len(await request.body())}
    with TestClient(app) as client:
        assert client.post('/echo', content=b'1234').json() == {'length': 4}
        assert client.post('/echo', content=b'1'*17).status_code == 413
        assert client.post('/echo', content=b'1234', headers={'Content-Length':'1'}).status_code == 400
