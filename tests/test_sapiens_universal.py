import json
import pytest
from super_professeur.sapiens_universal import generate,validate,export,evaluate

@pytest.fixture(scope="module")
def data():
    return generate()

def test_corpus(data):
    m=validate(data)
    assert m["counts"]=={"train":800,"validation":200,"transfer":200}
    assert len(m["domains"]["train"])==10
    assert all(n==80 for n in m["domains"]["train"].values())
    assert not m["training_performed"]
    assert {r["family"] for r in data["train"]}.isdisjoint({r["family"] for r in data["transfer"]})
    for split,rows in data.items():
        assert sum(r["language"]=="fr" for r in rows)==len(rows)//2

def test_evaluation(data):
    outputs=[{"id":r["id"],"answer":r["expected"],"unit":r["unit"]} for r in data["transfer"]]
    assert evaluate("transfer",outputs)["correct"]==200
    outputs[0]["unit"]="wrong"
    assert evaluate("transfer",outputs)["correct"]==199
    outputs[0]["id"]=data["train"][0]["id"]
    with pytest.raises(ValueError):
        evaluate("transfer",outputs)

def test_export(tmp_path):
    target=tmp_path/"corpus"
    m=export(target)
    assert len(m["files_sha256"])==5
    training=[json.loads(x) for x in (target/"train.jsonl").read_text().splitlines()]
    validation=[json.loads(x) for x in (target/"validation.jsonl").read_text().splitlines()]
    assert all("completion" in r for r in training)
    assert all("completion" not in r and "expected" not in r for r in validation)
    with pytest.raises(FileExistsError):
        export(target)
