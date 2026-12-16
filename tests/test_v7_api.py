import unittest
from fastapi import FastAPI, HTTPException, Request
from fastapi.testclient import TestClient
from super_professeur.sapiens_v7_api import build_v7_router
from super_professeur.sapiens_v7_science import _digest


class V7API(unittest.TestCase):
    def setUp(self):
        app = FastAPI()
        self.calls = []
        def auth(request: Request):
            if request.headers.get('authorization') != 'Bearer fixture':
                raise HTTPException(401)
            return {'id': 1}
        def limit(request, action):
            self.calls.append(action)
            if request.headers.get('x-test-limit') == 'yes':
                raise HTTPException(429)
        app.include_router(build_v7_router(auth, limit))
        self.client = TestClient(app)
        self.headers = {'authorization':'Bearer fixture'}
        self.base = '/v1/sapiens/v7'
        self.calc = dict(question='12 ml/min for 5 minutes.', raw='N1*N2',
                         requirements={'rate':{'unit':'ml/min','domain':'positive'},'time':{'unit':'min','domain':'positive'}},
                         evidence=[dict(field='rate',value='12',unit='ml/min',source='s1'),dict(field='time',value='5',unit='min',source='s2')],
                         quantity_fields={'N1':'rate','N2':'time'})
        self.protocol = dict(hypothesis='test',method='measurement',conditions=[dict(id='a',unit='m',lower='1',upper='3'),dict(id='b',unit='m',lower='4',upper='6')])
    def post(self, path, body):
        return self.client.post(self.base+path,json=body,headers=self.headers)
    def test_auth_every_route(self):
        self.assertEqual(self.client.get(self.base+'/status').status_code,401)
        for path,data in [('/athena/guided',dict(family='flow',seed=0)),('/calculation/check',self.calc),('/prometheus/protocol',self.protocol)]:
            self.assertEqual(self.client.post(self.base+path,json=data).status_code,401)
        self.assertEqual(self.client.post(self.base+'/prometheus/audit',json={}).status_code,401)
        self.assertEqual(self.calls,[])
    def test_status(self):
        r=self.client.get(self.base+'/status',headers=self.headers).json()
        self.assertFalse(r['release_ready']);self.assertFalse(r['training_enabled']);self.assertEqual(r['model_calls'],0)
    def test_rate_limit(self):
        r=self.client.get(self.base+'/status',headers=self.headers|{'x-test-limit':'yes'})
        self.assertEqual(r.status_code,429)
    def test_athena(self):
        r=self.post('/athena/guided',dict(family='flow',seed=0,events=[dict(action='hint')]))
        self.assertEqual(r.status_code,200);self.assertTrue(r.json()['hint_used_current']);self.assertFalse(r.json()['mastery_certified'])
    def test_athena_strict(self):
        for data in [dict(family='flow',seed=True),dict(family='flow',seed=0,events=[dict(action='hint',answer=None)]),dict(family='flow',seed=0,events=[dict(action='hint')]*25)]:
            self.assertEqual(self.post('/athena/guided',data).status_code,422)
    def test_calculation(self):
        r=self.post('/calculation/check',self.calc);self.assertEqual(r.status_code,200);d=r.json()
        self.assertEqual(d['answer'],'60');self.assertFalse(d['semantic_verified']);self.assertFalse(d['source_authenticated']);self.assertEqual(d['evidence_origin'],'client_declared')
    def test_missing(self):
        self.calc['evidence'].pop();r=self.post('/calculation/check',self.calc).json();self.assertEqual(r['reason'],'missing_evidence')
    def test_reject_extra(self):
        self.calc['expected']='60';self.assertEqual(self.post('/calculation/check',self.calc).status_code,422)
    def test_strict_values(self):
        self.calc['evidence'][0]['value']=12;self.assertEqual(self.post('/calculation/check',self.calc).status_code,422)
    def test_protocol_audit(self):
        p=self.post('/prometheus/protocol',self.protocol).json()
        rows=[dict(id=f'r{i}',group=g,condition=c,unit='m',value=v,uncertainty='0',source_sha256=f'{i+1:064x}',protocol_sha256=p['protocol_sha256']) for i,(g,c,v) in enumerate([('g1','a','2'),('g1','b','5'),('g2','a','2'),('g2','b','5')])]
        payload=dict(protocol=p,observations=rows,protocol_sha256=p['protocol_sha256'],evidence_sha256=_digest(rows))
        r=self.post('/prometheus/audit',payload);self.assertEqual(r.status_code,200);self.assertEqual(r.json()['status'],'compatible_declared_replications');self.assertFalse(r.json()['hypothesis_proven'])
        rows[0]['value']='10';self.assertEqual(self.post('/prometheus/audit',payload).status_code,422)
        payload['evidence_sha256']=_digest(rows);self.assertEqual(self.post('/prometheus/audit',payload).json()['status'],'counterexample_candidate')
    def test_bad_protocol(self):
        self.protocol['conditions'][0]['lower']='9';self.assertEqual(self.post('/prometheus/protocol',self.protocol).status_code,422)
    def test_no_execution_endpoints(self):
        for path in ('/train','/qualify','/model/infer'):
            self.assertEqual(self.post(path,{}).status_code,404)
