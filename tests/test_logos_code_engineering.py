import pytest
from logos_code_engineering import apply_plan, digest


def edit(path, old, new):
    return {'path': path, 'expected_sha256': None if old is None else digest(old), 'content': new}


def test_multi_file_atomic():
    original = {'a.py': 'x=1', 'b.py': 'from a import x'}
    result, report = apply_plan(original, [edit('a.py', 'x=1', 'x=2'), edit('b.py', 'from a import x', None), edit('c.py', None, 'from a import x')])
    assert result == {'a.py': 'x=2', 'c.py': 'from a import x'}
    assert original == {'a.py': 'x=1', 'b.py': 'from a import x'}
    assert len(report['edits']) == 3 and not report['ready_for_release']


def test_stale_atomic():
    original = {'a.py': 'x=1'}
    with pytest.raises(ValueError):
        apply_plan(original, [edit('b.py', None, 'y=1'), edit('a.py', 'x=0', 'x=2')])
    assert original == {'a.py': 'x=1'}


@pytest.mark.parametrize('path', ['../a.py', '/a.py', 'a\\b.py', 'C:x.py', '.git/config', 'a//b.py', 'a\n.py', '.'])
def test_invalid_paths(path):
    with pytest.raises(ValueError):
        apply_plan({}, [edit(path, None, 'x=1')])


def test_invalid_syntax():
    with pytest.raises(SyntaxError):
        apply_plan({}, [edit('a.py', None, 'def :')])


def test_never_executes():
    result, report = apply_plan({}, [edit('a.py', None, 'raise RuntimeError()')])
    assert 'a.py' in result and not report['runtime_verified']


def test_case_collision():
    with pytest.raises(ValueError):
        apply_plan({'a.py': 'x=1'}, [edit('A.py', None, 'x=2')])


def test_file_directory_collision():
    with pytest.raises(ValueError):
        apply_plan({'a': 'x'}, [edit('a/b.py', None, 'x=2')])


def test_duplicate():
    with pytest.raises(ValueError):
        apply_plan({}, [edit('a.py', None, 'x=1'), edit('a.py', None, 'x=2')])


def test_delete_missing():
    with pytest.raises(ValueError):
        apply_plan({}, [edit('a.py', None, None)])


def test_limits():
    with pytest.raises(ValueError):
        apply_plan({}, [])
    with pytest.raises(ValueError):
        apply_plan({}, [edit('a.txt', None, 'x' * (8 * 1024 * 1024 + 1))])
