import pytest
from logos_code_engineering import digest
from logos_code_integration import prepare_repair, project_digest


def edit(path, old, new):
    return {'path': path, 'expected_sha256': None if old is None else digest(old), 'content': new}


def test_repair():
    files = {'a.py': 'x=1', 'b.py': 'from a import x'}
    trace = '  File "/work/a.py", line 1, in f\nValueError: private'
    candidate, r = prepare_repair(files, [edit('a.py', 'x=1', 'x=2')], trace)
    assert files['a.py'] == 'x=1' and candidate['a.py'] == 'x=2'
    assert r['affected_modules'] == ['a', 'b']
    assert r['diagnosis']['target']['file'] == 'a.py'
    assert r['static_gate_passed'] and r['workflow_stage'] == 'TESTER'
    assert not r['runtime_verified'] and not r['ready_for_release']
    assert r['candidate_sha256'] == project_digest(candidate)


def test_cycle():
    _, r = prepare_repair({'a.py': '', 'b.py': 'import a'}, [edit('a.py', '', 'import b')])
    assert r['warnings']['new_cycles'] == [['a', 'b']] and not r['static_gate_passed']


def test_removed_import():
    _, r = prepare_repair({'a.py': '', 'b.py': 'import a'}, [edit('a.py', '', None)])
    assert r['affected_modules'] == ['a', 'b']
    assert r['warnings']['removed_local_imports'] == [['b', 'a']]
    assert not r['static_gate_passed']


def test_remaining_syntax():
    _, r = prepare_repair({'a.py': 'def :', 'b.py': ''}, [edit('b.py', '', 'x=1')])
    assert not r['static_gate_passed'] and 'a' in r['warnings']['syntax_or_import_errors']


def test_stale():
    files = {'a.py': 'x=1'}
    with pytest.raises(ValueError): prepare_repair(files, [edit('a.py', 'x=0', 'x=2')])
    assert files == {'a.py': 'x=1'}


def test_nonpython():
    _, r = prepare_repair({'README.md': 'old'}, [edit('README.md', 'old', 'new')])
    assert r['affected_modules'] == [] and not r['ready_for_release']


def test_digest_order():
    assert project_digest({'a.py': '', 'b.py': 'x=1'}) == project_digest({'b.py': 'x=1', 'a.py': ''})


def test_never_executes():
    _, r = prepare_repair({}, [edit('a.py', None, 'raise RuntimeError()')])
    assert r['static_gate_passed'] and not r['runtime_verified']


def test_removed_submodule_from_import():
    files = {'p/__init__.py': '', 'p/a.py': '', 'b.py': 'from p import a'}
    _, r = prepare_repair(files, [edit('p/a.py', '', None)])
    assert r['warnings']['removed_local_imports'] == [['b', 'p.a']]
    assert r['next_action'] == 'review_static_warnings'


def test_removed_submodule_relative_import():
    files = {'p/__init__.py': '', 'p/a.py': '', 'p/b.py': 'from . import a'}
    _, r = prepare_repair(files, [edit('p/a.py', '', None)])
    assert r['warnings']['removed_local_imports'] == [['p.b', 'p.a']]
    assert not r['static_gate_passed']


def test_removed_package_parent():
    files = {'p/__init__.py': '', 'p/a.py': '', 'b.py': 'import p.a'}
    _, r = prepare_repair(files, [edit('p/__init__.py', '', None)])
    assert r['warnings']['removed_local_imports'] == [['b', 'p']]


@pytest.mark.parametrize('bad', ['return 1', 'break', 'continue', 'nonlocal x'])
def test_contextual_syntax(bad):
    _, r = prepare_repair({'a.py': ''}, [edit('a.py', '', bad)])
    assert 'a' in r['warnings']['syntax_or_import_errors']
    assert not r['static_gate_passed']
    assert r['next_action'] == 'review_static_warnings'


def test_clean_next_action():
    _, r = prepare_repair({}, [edit('a.py', None, 'raise RuntimeError()')])
    assert r['next_action'] == 'run_isolated_tests'
    assert not r['runtime_verified']



def test_package_from_import_not_self_cycle():
    files = {'p/__init__.py': '', 'p/a.py': ''}
    _, r = prepare_repair(files, [edit('p/__init__.py', '', 'from . import a')])
    assert r['static_gate_passed']
    assert r['warnings']['new_cycles'] == []


def test_new_edge_in_existing_cycle():
    files = {'a.py': 'import b', 'b.py': 'import c', 'c.py': 'import a'}
    _, r = prepare_repair(files, [edit('a.py', 'import b', 'import b\nimport c')])
    assert r['warnings']['new_cycles'] == []
    assert r['warnings']['new_cyclic_edges'] == [['a', 'c']]
    assert not r['static_gate_passed']


def test_explicit_self_import_still_cycle():
    _, r = prepare_repair({'a.py': ''}, [edit('a.py', '', 'import a')])
    assert r['warnings']['new_cycles'] == [['a']]
    assert not r['static_gate_passed']
