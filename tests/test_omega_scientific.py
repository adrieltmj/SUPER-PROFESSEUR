import json
import pytest
from fastapi import FastAPI, Header, HTTPException
from fastapi.testclient import TestClient
from super_professeur import omega_scientific as o
from super_professeur.titan_adaptive import ScienceSession

@pytest.fixture
def client():
    app=FastAPI()
    def user(authorization: str = Header(default='')):
        if authorization not in ('Bearer a','Bearer b'): raise HTTPException(401)
        return {'id':1 if authorization=='Bearer a' else 2}
    app.include_router(o.build_omega_router(user,lambda req,action:None,lambda:ScienceSession(2,2*1024**3)))
    return TestClient(app)

A={'Authorization':'Bearer a'}; B={'Authorization':'Bearer b'}
RAW=json.dumps({'tool':'polynomial_identity','arguments':{'left':[],'right':[],'variables':1,'language':'fr'}})

def prepare(client,headers=A,raw=RAW):
    return client.post('/v1/identitas/prepare',headers=headers,json={'raw':raw})

def execute(client,ticket,headers=A):
    return client.post('/v1/identitas/execute',headers=headers,json={'approval':ticket})

def test_page(client):
    r=client.get('/identitas'); assert r.status_code==200 and 'Confirmer le calcul local' in r.text
    assert 'sha256-' in r.headers['content-security-policy'] and "frame-ancestors 'none'" in r.headers['content-security-policy']

def test_auth(client):
    assert prepare(client,{}).status_code==401
    assert execute(client,'a'*43,{}).status_code==401

def test_cycle(client):
    p=prepare(client).json(); assert not p['execution_authorized']
    r=execute(client,p['approval']); assert r.status_code==200 and r.json()['receipt']['result']['status']=='proved'
    assert r.json()['budget']['remaining_calls']==9
    assert execute(client,p['approval']).status_code==403

def test_owner(client):
    p=prepare(client).json(); assert execute(client,p['approval'],B).status_code==403
    assert execute(client,p['approval']).status_code==200

def test_replaced(client):
    a=prepare(client).json()['approval']; b=prepare(client).json()['approval']
    assert a!=b and execute(client,a).status_code==403 and execute(client,b).status_code==200

def test_expired(client,monkeypatch):
    monkeypatch.setattr(o.time,'monotonic',lambda:100)
    p=prepare(client).json(); monkeypatch.setattr(o.time,'monotonic',lambda:401)
    assert execute(client,p['approval']).status_code==403

def test_invalid(client):
    assert prepare(client,raw='{"tool":"shell","arguments":{}}').status_code==422
    assert execute(client,'é'*43).status_code==422

def test_replay_new_ticket(client):
    assert execute(client,prepare(client).json()['approval']).status_code==200
    assert execute(client,prepare(client).json()['approval']).status_code==429
