import json
import sys
import types
from pathlib import Path
from fastapi import FastAPI, HTTPException, Request
from fastapi.testclient import TestClient
import pytest
from super_professeur.professeur_ui import build_professeur_router, _model_answer, HTML, _hash


@pytest.fixture
def harness(monkeypatch):
    class ProviderError(Exception): pass
    class ModelRequest:
        def __init__(self,instruction,max_output_tokens):
            self.instruction=instruction;self.max_output_tokens=max_output_tokens
    def exact(q,k):
        return {'status':'solved','verified':True,'answer':'7'} if q=='Résous ceci' else {'status':'unsupported_question'}
    def teach(k,q):
        if q=='Cours témoin':
            return {'status':'curated_reference','explanations':[{'text':'Une explication','citation':'ref'}], 'references':[{'id':'ref','title':'Cours','source':'Source locale'}],'activity':'Reformulez.'}
        return {'status':'insufficient_evidence'}
    for name,attrs in {'hybrid':{'answer_question':exact},'intelligence':{'teach':teach},'contracts':{'ModelRequest':ModelRequest},'providers':{'ProviderError':ProviderError}}.items():
        monkeypatch.setitem(sys.modules,'super_professeur.'+name,types.SimpleNamespace(**attrs))
    def current_user(request:Request):
        if request.headers.get('authorization')!='Bearer test-token':raise HTTPException(401,'Auth required')
        return {'id':1}
    calls=[]
    def build(provider=None):
        app=FastAPI();app.include_router(build_professeur_router(object(),current_user,lambda req,action:calls.append(action),provider));return TestClient(app)
    return build,calls,ProviderError


def test_home_and_csp(harness):
    build,_,_=harness;c=build();r=c.get('/')
    assert r.status_code==200 and r.text==HTML and c.get('/professeur').text==HTML
    assert 'sha256-'+_hash('script') in r.headers['content-security-policy']
    assert 'sha256-'+_hash('style') in r.headers['content-security-policy']
    assert 'unsafe-inline' not in r.headers['content-security-policy']
    assert r.headers['cache-control']=='no-store'


def test_dialogue_auth_and_strict_validation(harness):
    build,calls,_=harness;c=build();path='/v1/professeur/dialogue';h={'Authorization':'Bearer test-token'}
    assert c.post(path,json={'question':'test'}).status_code==401
    for p in ({'question':' '},{'question':'x'*2001},{'question':'test','unknown':True},{'question':'test','history':[{'question':'a','answer':'b'}]*5}):
        assert c.post(path,json=p,headers=h).status_code==422
    assert not calls


def test_controlled_and_curated_and_unavailable(harness):
    build,calls,_=harness;c=build();h={'Authorization':'Bearer test-token'}
    def ask(q):return c.post('/v1/professeur/dialogue',json={'question':q},headers=h).json()
    assert ask('Résous ceci')['text']=='Résultat contrôlé : 7'
    assert 'Source locale' in ask('Cours témoin')['text']
    assert ask('Autre question')['status']=='insufficient_evidence' and len(calls)==3


def test_neural_tool_and_history(harness):
    build,_,_=harness
    class Provider:
        async def generate(self,r):
            assert 'Ancienne question' in r.instruction and r.max_output_tokens==384
            return types.SimpleNamespace(text=json.dumps({'text':'Voici un calcul','tool':{'kind':'calculator','expression':'2*3'}}),provider='test')
    c=build(Provider());r=c.post('/v1/professeur/dialogue',headers={'Authorization':'Bearer test-token'},json={'question':'Nouvelle question','history':[{'question':'Ancienne question','answer':'Réponse'}]}).json()
    assert r['tool']=={'kind':'calculator','expression':'2*3'} and r['status']=='unverified_model_draft'


def test_model_output_allowlist():
    for t in ({'kind':'execute','expression':'danger'},{'kind':'calculator','expression':'alert(1)'},{'kind':'heart','expression':'x'},{'kind':'symbolic','expression':'x'*161}):
        assert _model_answer(json.dumps({'text':'test','tool':t}))==('test',None)
    assert _model_answer('{"text":"a","text":"b","tool":null}')[1] is None
    assert _model_answer('plain text')==('plain text',None)
    assert _model_answer(json.dumps({'text':'Cours','tool':{'kind':'symbolic','expression':'x^2*sin(x)'}}))[1]['kind']=='symbolic'


def test_unavailable_neural_provider(harness):
    build,_,error=harness
    class Provider:
        async def generate(self,r):raise error('fixture')
    r=build(Provider()).post('/v1/professeur/dialogue',headers={'Authorization':'Bearer test-token'},json={'question':'test'}).json()
    assert r['status']=='model_unavailable' and r['tool'] is None
