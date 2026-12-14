import pytest
from super_professeur.logos_reasoning_pilot import curriculum
from super_professeur.logos_reasoning_verifier import verify,audit

def test_all_teacher_traces_certified():
    for rows in curriculum().values():
        for row in rows:
            assert verify(row,row["chosen"])=={"status":"verified","final_correct":True,"trace_certified":True}

def test_correct_answer_does_not_certify_wrong_work():
    row=curriculum()["train"][0]
    raw=row["chosen"].replace(" - 1 "," - 2 ",1)
    assert raw!=row["chosen"]
    result=verify(row,raw)
    assert result["status"]=="invalid" and result["final_correct"]
    assert not result["trace_certified"]

def test_unsupported_and_invalid():
    row=curriculum()["train"][0]
    assert verify(row,"Answer: "+row["expected"])["status"]=="unsupported"
    assert verify(row,"Answer: 1/0")["status"]=="invalid"
    assert verify(row,"x"*4097)["status"]=="unsupported"
    assert verify(row,"Answer: 1e999999999")["status"]=="unsupported"

def test_audit_and_identity_gate():
    data=curriculum()
    report={split:{phase:[{"id":r["id"],"raw":r["chosen"]} for r in data[split]]
                   for phase in ("before","after")} for split in ("development","transfer")}
    result=audit(report)
    assert result["evaluation"]["transfer"]["after"]["trace_certified"]==16
    assert not result["automatic_promotion"]
    report["transfer"]["after"].reverse()
    with pytest.raises(ValueError):
        audit(report)
