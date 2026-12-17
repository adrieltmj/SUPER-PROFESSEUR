import json
import pytest
from logos_code_neural_bridge import request, propose

FILES = {'a.py': 'x=1', 'private.txt': 'secret'}


def backend(edit=False, **overrides):
    def run(text):
        p = json.loads(text)
        r = {'role': p['role'], 'base_sha256': p['base_sha256'], 'notes': 'proposal', 'edits': []}
        if edit:
            r['edits'] = [{'path': 'a.py', 'expected_sha256': p['writable']['a.py'], 'content': 'x=2'}]
        r.update(overrides)
        return json.dumps(r)
    return run


def call(fn, role='CODER', writable=('a.py',)):
    return propose(FILES, role, 'fix x', ['a.py'], writable, fn)


def test_proposal():
    candidate, report = call(backend(True))
    assert candidate['a.py'] == 'x=2' and FILES['a.py'] == 'x=1'
    assert report['static_report']['static_gate_passed'] and not report['runtime_verified']


def test_context():
    p, text = request(FILES, 'ARCHITECT', 'plan', ['a.py'])
    assert 'private.txt' not in text and 'secret' not in text and not p['writable']


@pytest.mark.parametrize('role', ['ARCHITECT','REVIEWER','TESTER','UNKNOWN'])
def test_roles(role):
    with pytest.raises(ValueError): call(backend(True), role)


@pytest.mark.parametrize('role', ['ARCHITECT','REVIEWER','CODER','DEBUGGER','OPTIMIZER'])
def test_advice(role):
    _, r = call(backend(), role, ())
    assert r['role'] == role and r['static_report'] is None and not r['ready_for_release']


@pytest.mark.parametrize('overrides', [{'role':'TESTER'}, {'base_sha256':'a'*64}, {'passed':True}, {'edits':[{'path':'private.txt','expected_sha256':None,'content':'bad'}]}, {'edits':[{'path':'a.py','expected_sha256':None,'content':'bad'}]}])
def test_reject(overrides):
    with pytest.raises(ValueError): call(backend(**overrides))


def test_duplicate_json():
    with pytest.raises(ValueError): call(lambda _: '{"role":"CODER","role":"TESTER"}')


def test_size():
    with pytest.raises(ValueError): call(lambda _: 'x'*65537)
    with pytest.raises(ValueError): request({'a.py':'x'*65537},'CODER','fix',['a.py'])


def test_hidden_target():
    with pytest.raises(ValueError): request(FILES,'CODER','fix',['a.py'],['private.txt'])


def test_no_tester():
    with pytest.raises(ValueError): call(backend(), 'TESTER', ())
