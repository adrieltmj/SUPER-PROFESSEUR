import pytest
from super_professeur.sapiens_shared_diagnostic import training_diagnostic
from super_professeur.sapiens_curriculum_v2 import generate
def test_perfect_train_is_not_error():
    rows=generate()["train"]
    report={"total":len(rows),"records":[{"id":r["id"],"completed":True,"output":r["chosen"]} for r in rows]}
    assert training_diagnostic(rows,report)=={"correct":384,"total":384,"errors":0,"targeted_replay_possible":False}
    report["records"][0]["completed"]=False
    with pytest.raises(ValueError):training_diagnostic(rows,report)
