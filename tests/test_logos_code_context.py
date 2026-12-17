import json
import pytest
from logos_code_context import select_context, terms
from logos_code_neural_bridge import request, propose

FILES = {'billing.py': 'from money import cents\ndef invoice(): return cents(1)',
         'money.py': 'def cents(x): return x*100', 'private.txt': 'invoice secret',
         'unrelated.py': 'x=1'}
ALLOWED = ['billing.py', 'money.py', 'unrelated.py']


def select(task='fix invoice', **kwargs):
    return select_context(FILES, 'CODER', task, ALLOWED, **kwargs)


def test_dependencies_and_private():
    r = select()
    assert r['selected'] == ['billing.py', 'money.py']
    _, text = request(FILES, 'CODER', 'fix invoice', r['selected'])
    assert 'secret' not in text and 'private.txt' not in text
    assert r['serialized_bytes'] == len(text.encode('utf-8'))


def test_reverse_dependency():
    files = dict(FILES, **{'money.py': '# rounding policy\ndef cents(x): return x*100'})
    assert select_context(files, 'CODER', 'rounding', ALLOWED)['selected'] == ['money.py', 'billing.py']


def test_mandatory():
    assert select('unmatched', writable=['money.py'], max_files=1)['selected'] == ['money.py']


def test_disallowed_write():
    with pytest.raises(ValueError): select(writable=['private.txt'])


def test_mandatory_budget():
    with pytest.raises(ValueError): select(writable=['money.py'], byte_budget=10)


def test_skip_large():
    files = {'invoice.py': '# invoice\n' + 'x'*60000, 'invoice.txt': 'invoice'}
    r = select_context(files, 'CODER', 'invoice', list(files), byte_budget=1000)
    assert r['selected'] == ['invoice.txt'] and r['skipped_relevant'] == 1


def test_exact_utf8():
    files = {'a.txt': 'électricité'}
    r = select_context(files, 'ARCHITECT', 'électricité', list(files))
    _, text = request(files, 'ARCHITECT', 'électricité', r['selected'])
    assert r['serialized_bytes'] == len(text.encode('utf-8')) and r['token_count'] is None


def test_determinism():
    assert select() == select_context(dict(reversed(list(FILES.items()))), 'CODER', 'fix invoice', reversed(ALLOWED))


def test_no_match():
    assert select('unmatched')['selected'] == []


@pytest.mark.parametrize('allowed', [['unknown.py'], ['billing.py','billing.py']])
def test_invalid_allowlist(allowed):
    with pytest.raises(ValueError): select_context(FILES, 'CODER', 'fix', allowed)


@pytest.mark.parametrize('kwargs', [{'byte_budget': True}, {'max_files': 33}, {'max_files':0}])
def test_invalid_budget(kwargs):
    with pytest.raises(ValueError): select(**kwargs)


def test_tokenization():
    assert {'invoice','total','price'} <= terms('invoiceTotal_price')


def test_bridge_integration():
    r = select(writable=['billing.py'])
    def backend(text):
        payload = json.loads(text)
        assert set(payload['files']) == {'billing.py','money.py'}
        return json.dumps({'role':'CODER','base_sha256':payload['base_sha256'],'notes':'review','edits':[]})
    candidate, report = propose(FILES, 'CODER', 'fix invoice', r['selected'], ['billing.py'], backend)
    assert candidate == FILES and not report['ready_for_release']


def test_measured_context_reduction():
    files = dict(FILES, **{f'noise{i}.txt': 'z'*1000 for i in range(20)})
    allowed = [p for p in files if p != 'private.txt']
    r = select_context(files, 'CODER', 'fix invoice', allowed)
    _, full = request(files, 'CODER', 'fix invoice', allowed)
    assert r['serialized_bytes'] < len(full.encode('utf-8')) / 10
