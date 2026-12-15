import json
import pytest
from super_professeur.sapiens_unified import build,grade_one,grade,export
@pytest.fixture(scope="module")
def data():return build()
def test_counts(data):
    rows,original,m=data
    assert m["counts"]=={"train":2016,"validation":504,"transfer":504}
    assert len(original)==3024
    assert len(m["source_sha256"])==4
    assert not m["semantic_contamination_excluded"]
    for source in m["source_sha256"]:
        r=next(x for x in rows["train"] if x["source"]==source)
        assert grade_one(r,original[r["id"]],r["completion"])
        assert not grade_one(r,original[r["id"]],"")
def test_grade(data):
    rows,_,_=data
    outputs=[{"id":r["id"],"output":r["completion"]} for r in rows["transfer"]]
    assert grade("transfer",outputs)["correct"]==504
    outputs[0]["output"]=""
    assert grade("transfer",outputs)["correct"]==503
def test_export(tmp_path):
    target=tmp_path/"unified"
    assert len(export(target)["files_sha256"])==5
    r=json.loads((target/"validation.jsonl").read_text().splitlines()[0])
    assert "completion" not in r
    with pytest.raises(FileExistsError):export(target)
