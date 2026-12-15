import json
import pytest
from super_professeur.sapiens_advanced import generate,validate,task,grade,export

@pytest.fixture(scope="module")
def splits():
    return generate()

def test_corpus(splits):
    m=validate(splits)
    assert m["counts"]=={"train":768,"validation":192,"transfer":192}
    assert len(m["domains"]["train"])==8
    assert all(len(r["steps"])>=2 for rows in splits.values() for r in rows)
    assert not {r["family"] for r in splits["train"]}&{r["family"] for r in splits["transfer"]}

def test_known_examples():
    _,s=task("linear_system",3,4,2,"fr")
    assert [x["answer"] for x in s]==["3","3","4"]
    _,s=task("motion",3,4,2,"en")
    assert [x["answer"] for x in s]==["11","14"]
    _,s=task("parallel",2,3,6,"fr")
    assert [x["answer"] for x in s]==["3","2","5"]
    _,s=task("sets",3,4,2,"en")
    assert [x["answer"] for x in s]==["9","7"]

def test_grade(splits):
    rows=splits["transfer"]
    outputs=[{"id":r["id"],"steps":[{k:s[k] for k in ("key","answer","unit")} for s in r["steps"]]} for r in rows]
    assert grade("transfer",outputs)["all_steps_correct"]==192
    full=[{"id":r["id"],"steps":r["steps"]} for r in rows]
    assert grade("transfer",full)["all_steps_correct"]==192
    outputs[0]["steps"][0]["unit"]="wrong"
    report=grade("transfer",outputs)
    assert report["all_steps_correct"]==191
    assert not report["reasoning_semantics_verified"]
    outputs[0]["id"]=splits["train"][0]["id"]
    with pytest.raises(ValueError):
        grade("transfer",outputs)

def test_export(tmp_path):
    path=tmp_path/"advanced"
    m=export(path)
    assert len(m["files_sha256"])==5
    p=json.loads((path/"validation.jsonl").read_text().splitlines()[0])
    assert "completion" not in p and "steps" not in p
    with pytest.raises(FileExistsError):
        export(path)
