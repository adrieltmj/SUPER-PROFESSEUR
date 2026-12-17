import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import pytest
from logos_code_debugger import diagnose

def trace(path='app.py', line=1, kind='KeyError'):
    return f'Traceback (most recent call last):\n  File "{path}", line {line}, in run\n    fail()\n{kind}: confidential payload'

def test_local():
    r=diagnose(trace('/work/app.py'), {'app.py':'x=1'})
    assert r['target']['file']=='app.py' and r['exception']=='KeyError'
    assert 'confidential' not in str(r) and not r['verified_fix']

def test_external():
    assert diagnose(trace('/external/lib.py'),{'app.py':'x=1'})['target'] is None

def test_ambiguous():
    assert diagnose(trace('/work/p/app.py'),{'app.py':'x=1','p/app.py':'x=2'})['target'] is None

def test_line():
    assert diagnose(trace(line=9),{'app.py':'x=1'})['target'] is None

def test_syntax():
    assert diagnose('',{'app.py':'def :'})['syntax_errors'][0]['line']==1

def test_never_executes():
    assert not diagnose('',{'app.py':'raise RuntimeError()'})['syntax_errors']

def test_windows():
    assert diagnose(trace(r'C:\work\app.py'),{'app.py':'x=1'})['target']['file']=='app.py'

def test_nested():
    t=trace()+'\n  File "/lib/a.py", line 2, in f\nValueError: bad'
    r=diagnose(t,{'app.py':'x=1'}); assert r['target']['file']=='app.py' and r['exception']=='ValueError'

@pytest.mark.parametrize('name',['../app.py','/app.py','p\\app.py','p//app.py','app.txt'])
def test_bad_path(name):
    with pytest.raises(ValueError): diagnose('',{name:''})

def test_limits():
    with pytest.raises(ValueError): diagnose('x'*65537,{})

def test_unknown():
    r=diagnose('',{}); assert r['exception'] is None and len(r['plan'])==4
