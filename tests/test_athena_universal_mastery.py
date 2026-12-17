import hashlib
import hmac
import pytest
from athena_universal_mastery import curriculum, assess, assessment_message
from logos_code_execution_policy import sha

KEY = b'k'*32
MODEL = 'a'*64


def batch(targets=('mathematics:1',), n=30, passes=24):
    manifest = {sha([t,i]):t for t in targets for i in range(n)}
    rows = [{'task':sha([t,i]),'passed':i<passes,'evidence':sha(['evidence',t,i])}
            for t in targets for i in range(n)]
    b = {'model':MODEL,'curriculum':curriculum()['curriculum_sha256'],
         'manifest':sha(manifest),'results':rows}
    return manifest,b


def sign(b):
    return hmac.new(KEY,assessment_message(b),hashlib.sha256).hexdigest()


def run(m,b):
    return assess(m,b,sign(b),KEY,model=MODEL)


def test_coverage():
    c=curriculum(); rows=c['targets']
    assert len(rows)==216 and len({r['id'] for r in rows})==216
    assert len({r['discipline'] for r in rows})==36 and len({r['family'] for r in rows})==6
    assert all(r['status']=='planned' and r['target'] for r in rows)
    assert not c['expertise_certified']


def test_prerequisites():
    rows=curriculum()['targets']; seen=set()
    for r in rows:
        assert r['prerequisite'] is None or r['prerequisite'] in seen
        seen.add(r['id'])


def test_fresh_catalogue():
    c=curriculum(); c['targets'][0]['target']='wrong'
    assert curriculum()['targets'][0]['target']=='arithmetic'


def test_gate():
    r=run(*batch()); assert r['targets']['mathematics:1']['progression_gate']
    assert not r['expertise_certified'] and not r['training_authorized']
    assert r['targets']['physics:1']['n']==0


def test_progression():
    r=run(*batch(('mathematics:2',)))['targets']['mathematics:2']
    assert r['numeric_gate'] and not r['progression_gate']
    r=run(*batch(('mathematics:1','mathematics:2')))['targets']['mathematics:2']
    assert r['progression_gate']


@pytest.mark.parametrize('n,passes',[(29,29),(30,23)])
def test_insufficient(n,passes):
    assert not run(*batch(n=n,passes=passes))['targets']['mathematics:1']['numeric_gate']


def test_tamper():
    m,b=batch(); tag=sign(b); b['results'][0]['passed']=False
    with pytest.raises(ValueError): assess(m,b,tag,KEY,model=MODEL)


@pytest.mark.parametrize('fault',['duplicate','missing','scope','unknown','boolean','evidence'])
def test_invalid(fault):
    m,b=batch()
    if fault=='duplicate': b['results'][1]=b['results'][0]
    if fault=='missing': b['results'].pop()
    if fault=='scope': b['model']='c'*64
    if fault=='unknown': m[next(iter(m))]='unknown:1'; b['manifest']=sha(m)
    if fault=='boolean': b['results'][0]['passed']=1
    if fault=='evidence': b['results'][0]['evidence']='bad'
    with pytest.raises(ValueError): run(m,b)
