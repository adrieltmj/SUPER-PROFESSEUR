import json
import pytest
from fastapi import FastAPI, Header, HTTPException
from fastapi.testclient import TestClient
from super_professeur.auth import Auth, AuthError
from super_professeur.storage import Store
from super_professeur.omega_scientific import build_omega_router
from super_professeur.titan_adaptive import ScienceSession
from super_professeur.athena_eternal import AthenaMemory
from super_professeur.identitas_integration import polynomial_cycle
from super_professeur.identitas_physics import oscillator_cycle
from super_professeur.metacognition_evolution import assess

RAW=json.dumps(dict(tool='polynomial_identity',arguments=dict(left=[],right=[],variables=1,language='fr')))


def test_session_binding(tmp_path):
    store=Store(str(tmp_path/'real.sqlite3')); store.initialize()
    auth=Auth(store,600)
    auth.register('researcher','local-test-password')
    a=auth.login('researcher','local-test-password')
    b=auth.login('researcher','local-test-password')
    app=FastAPI()
    def current_user(authorization: str=Header(default='')):
        try: return auth.resolve(authorization.removeprefix('Bearer '))
        except AuthError: raise HTTPException(401)
    app.include_router(build_omega_router(current_user,lambda req,action:None,lambda:ScienceSession(2,2*1024**3)))
    with TestClient(app) as client:
        h=lambda token: {'Authorization':'Bearer '+token}
        p=client.post('/v1/identitas/prepare',headers=h(a),json={'raw':RAW}).json()
        body={'approval':p['approval']}
        assert client.post('/v1/identitas/execute',headers=h(b),json=body).status_code==403
        auth.revoke(a)
        assert client.post('/v1/identitas/execute',headers=h(a),json=body).status_code==401
        assert client.post('/v1/identitas/execute',headers=h(b),json=body).status_code==403
        p=client.post('/v1/identitas/prepare',headers=h(b),json={'raw':RAW}).json()
        assert client.post('/v1/identitas/execute',headers=h(b),json={'approval':p['approval']}).status_code==200


@pytest.mark.parametrize('reserved,action', [(['16','25'],'seek_independent_sequence_evidence'),(['17','25'],'inspect_counterexample')])
def test_real_math_feedback_and_persistence(tmp_path,reserved,action):
    r=polynomial_cycle(['0','1','4','9'],reserved,[dict(powers=[2],coefficient='1')])
    feedback=assess(r)
    assert feedback['actions'][0]['code']==action
    store=Store(str(tmp_path/'scientific.db')); store.initialize()
    with store.connect() as db: db.execute('INSERT INTO users VALUES(?,?,?,?)',(1,'researcher','dummy',0))
    memory=AthenaMemory(store); memory.initialize()
    saved=memory.save(1,'math',r['journal'])
    assert AthenaMemory(Store(store.path)).load(1,'math',saved['head'])['events']==r['journal']


@pytest.mark.parametrize('steps,tolerance,action', [(120,'1/10000','seek_empirical_evidence'),(60,'0','review_resolution')])
def test_real_physics_feedback(steps,tolerance,action):
    r=oscillator_cycle([1,2,3],[4,5],steps=steps,tolerance=tolerance)
    assert assess(r)['actions'][0]['code']==action
