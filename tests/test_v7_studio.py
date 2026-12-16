import re
from fastapi import FastAPI
from fastapi.testclient import TestClient
from super_professeur.sapiens_v7_studio import build_studio_router, STYLE, SCRIPT, _hash


def test_studio_public_shell():
    app = FastAPI()
    app.include_router(build_studio_router())
    response = TestClient(app).get('/studio')
    assert response.status_code == 200
    assert 'SUPER PROFESSEUR' in response.text
    assert response.headers['cache-control'] == 'no-store'
    assert response.headers['x-frame-options'] == 'DENY'
    assert '"/studio"' not in TestClient(app).get('/openapi.json').text


def test_studio_csp():
    app = FastAPI()
    app.include_router(build_studio_router())
    response = TestClient(app).get('/studio')
    csp = response.headers['content-security-policy']
    for tag, source in [('style', STYLE), ('script', SCRIPT)]:
        assert re.search(r'<'+tag+r'>(.*?)</'+tag+r'>', response.text, re.S).group(1) == source
        assert "'sha256-"+_hash(source)+"'" in csp
    assert "'unsafe-inline'" not in csp
    assert "connect-src 'self'" in csp


def test_studio_no_persistent_credentials_or_html_injection():
    assert all(x not in SCRIPT for x in ('localStorage', 'sessionStorage', 'innerHTML', 'eval(', 'document.cookie'))
    assert 'textContent' in SCRIPT
    assert "credentials:'omit'" in SCRIPT
