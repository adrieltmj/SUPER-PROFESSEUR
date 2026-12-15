import json
import pytest
from super_professeur import sapiens_v3_evaluate_saved as saved


def test_missing_baseline_rejected(tmp_path):
    with pytest.raises(ValueError):
        saved.load_baseline(tmp_path,{"test":[{"id":"x"}]})


def test_incomplete_baseline_rejected(tmp_path,monkeypatch):
    (tmp_path/"before-test.json").write_text(json.dumps({"completed":0}))
    monkeypatch.setattr(saved,"audit_report",lambda report,rows:True)
    with pytest.raises(ValueError):
        saved.load_baseline(tmp_path,{"test":[{"id":"x"}]})


def test_corrupt_baseline_rejected(tmp_path,monkeypatch):
    (tmp_path/"before-test.json").write_text(json.dumps({"completed":1}))
    monkeypatch.setattr(saved,"audit_report",lambda report,rows:False)
    with pytest.raises(ValueError):
        saved.load_baseline(tmp_path,{"test":[{"id":"x"}]})


def test_baseline_accepted_only_after_audit(tmp_path,monkeypatch):
    report={"completed":1}
    (tmp_path/"before-test.json").write_text(json.dumps(report))
    monkeypatch.setattr(saved,"audit_report",lambda r,rows:r==report and len(rows)==1)
    assert saved.load_baseline(tmp_path,{"test":[{"id":"x"}]})=={"test":report}


def test_refuse_overwrite_or_invalid_device(tmp_path):
    with pytest.raises(ValueError):saved.run(tmp_path,tmp_path,"a"*64,"cpu")
    with pytest.raises(ValueError):saved.run(tmp_path,tmp_path/"new","a"*64,"auto")
