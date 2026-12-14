import json
import pytest
from super_professeur import professor_infinity_footprint as footprint

def test_report_exact_aggregation(monkeypatch):
    monkeypatch.setattr(footprint,"asset_sizes",lambda:{
        "one":{"raw_bytes":100,"gzip_bytes":20},
        "two":{"raw_bytes":300,"gzip_bytes":100},
    })
    r=footprint.report()
    assert r["total_raw_bytes"]==400
    assert r["total_gzip_bytes"]==120
    assert r["saved_transport_bytes"]==280
    assert r["transport_reduction_percent"]==70.0
    assert not r["installer_size_measured"]
    assert not r["memory_measured"]

@pytest.mark.parametrize("budget,exit_code,passed",[(120,0,True),(119,1,False)])
def test_cli_budget(monkeypatch,capsys,budget,exit_code,passed):
    monkeypatch.setattr(footprint,"asset_sizes",lambda:{"one":{"raw_bytes":400,"gzip_bytes":120}})
    assert footprint.main(["--max-gzip-bytes",str(budget)])==exit_code
    r=json.loads(capsys.readouterr().out)
    assert r["gzip_budget_passed"] is passed

def test_cli_without_budget(capsys):
    assert footprint.main([])==0
    r=json.loads(capsys.readouterr().out)
    assert len(r["assets"])==6
    assert 0<r["total_gzip_bytes"]<r["total_raw_bytes"]
    assert r["gzip_budget_passed"] is None

def test_invalid_budget():
    with pytest.raises(SystemExit) as exc:
        footprint.main(["--max-gzip-bytes","0"])
    assert exc.value.code==2
