import json
from types import SimpleNamespace
import subprocess
import pytest
from super_professeur import professor_infinity_dependencies as d

def entry(name="Example_Package",version="1.2",vulns=None):
    return {"name":name,"version":version,"vulns":vulns or []}

def test_normalization_and_fingerprint():
    assert d.canonical("Example_Package")=="example-package"
    assert d.fingerprint({"a":"1","b":"2"})==d.fingerprint({"b":"2","a":"1"})
    assert d.fingerprint({"a":"1"})!=d.fingerprint({"a":"2"})

def test_advisory_clean_complete():
    r=d.advisory_result({"dependencies":[entry()]},{"example-package":"1.2"},0)
    assert r["status"]=="no_known_findings"

def test_advisory_findings():
    r=d.advisory_result({"dependencies":[entry(vulns=[{"id":"TEST-ADVISORY"}])]},
                        {"example-package":"1.2"},1)
    assert r["status"]=="vulnerabilities_found"
    assert r["findings"][0]["id"]=="TEST-ADVISORY"

@pytest.mark.parametrize("items,code",[
    ([],0),([{"name":"example-package","skip_reason":"unknown"}],0),
    ([entry()],1)])
def test_advisory_incomplete(items,code):
    assert d.advisory_result({"dependencies":items},{"example-package":"1.2"},code)["status"]=="incomplete"

@pytest.mark.parametrize("items",[
    [entry(version="2")],[entry(name="unknown")],[entry(),entry()],
    [entry(vulns=[{}])]])
def test_reject_invalid_audit(items):
    with pytest.raises(ValueError):
        d.advisory_result({"dependencies":items},{"example-package":"1.2"},0)

def test_default_does_not_audit(monkeypatch):
    calls=[]
    monkeypatch.setattr(d,"inventory",lambda:({"example-package":"1.2"},[]))
    def run(args,timeout):
        calls.append(args)
        return SimpleNamespace(returncode=0,stdout="")
    monkeypatch.setattr(d,"_run",run)
    r=d.report()
    assert calls==[["pip","check"]]
    assert r["advisory"]["status"]=="not_requested"
    assert not r["artifact_hashes_verified"] and not r["publication_authorized"]

def test_opt_in_scan(monkeypatch,capsys):
    monkeypatch.setattr(d,"inventory",lambda:({"example-package":"1.2"},[]))
    def run(args,timeout):
        if args[0]=="pip":
            return SimpleNamespace(returncode=0,stdout="")
        assert "--strict" in args
        return SimpleNamespace(returncode=0,stdout=json.dumps({"dependencies":[entry()]}))
    monkeypatch.setattr(d,"_run",run)
    assert d.main(["--audit"])==0
    assert json.loads(capsys.readouterr().out)["advisory"]["status"]=="no_known_findings"

def test_timeout_fails_closed(monkeypatch,capsys):
    monkeypatch.setattr(d,"inventory",lambda:({"example-package":"1.2"},[]))
    def run(args,timeout):
        raise subprocess.TimeoutExpired(args,timeout)
    monkeypatch.setattr(d,"_run",run)
    assert d.main(["--audit"])==1
    r=json.loads(capsys.readouterr().out)
    assert r["pip_check"]=="unavailable"
    assert r["advisory"]["status"]=="unavailable_or_invalid"
