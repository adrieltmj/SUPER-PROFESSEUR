import pytest
from super_professeur.sapiens_curriculum import generate
from super_professeur.sapiens_continual import replay,retention,export_replay

@pytest.fixture(scope="module")
def splits():
    return generate()

def outputs(rows,key="chosen"):
    return [{"id":r["id"],"output":r[key]} for r in rows]

def test_replay(splits):
    train=splits["train"]
    diagnostic=outputs(train)
    diagnostic[0]["output"]=train[0]["rejected"]
    rows,m=replay(diagnostic)
    assert len(rows)==193 and m["repeated_errors"]==1
    assert len({r["id"] for r in rows})==192
    assert sum(r["id"]==train[0]["id"] for r in rows)==2
    assert not set(r["id"] for r in rows)&{r["id"] for k in ("validation","transfer") for r in splits[k]}
    assert not m["training_performed"]
    assert all(r["completion"]==next(t["chosen"] for t in train if t["id"]==r["id"]) for r in rows)

def test_contamination(splits):
    diagnostic=outputs(splits["train"])
    diagnostic[0]=outputs(splits["validation"])[0]
    with pytest.raises(ValueError):
        replay(diagnostic)
    with pytest.raises(ValueError):
        replay(outputs(splits["train"])[:-1])

def test_retention(splits):
    before={k:outputs(splits[k],"rejected") for k in ("validation","transfer")}
    after={k:outputs(splits[k]) for k in before}
    r=retention(before,after)
    assert r["internal_gate_passed"]
    assert not r["automatic_promotion"]
    assert not r["independent_model_execution_verified"]
    after["validation"][0]["output"]=splits["validation"][0]["rejected"]
    before["validation"][0]["output"]=splits["validation"][0]["chosen"]
    r=retention(before,after)
    assert not r["internal_gate_passed"] and r["splits"]["validation"]["lost"]==1

def test_exports(splits,tmp_path):
    m=export_replay(outputs(splits["train"]),tmp_path)
    assert m["total"]==192
    assert (tmp_path/"manifest.json").is_file()
    with pytest.raises(FileExistsError):
        export_replay(outputs(splits["train"]),tmp_path)
