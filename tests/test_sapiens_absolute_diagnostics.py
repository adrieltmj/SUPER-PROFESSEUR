import json
import pytest
from super_professeur.sapiens_absolute_diagnostics import classify,report
from super_professeur.sapiens_staged_training import curriculum

def test_strict_and_wrapper_diagnostics():
    r={"source":"expanded","completion":'{"answer":"3","unit":"m"}'}
    assert classify(r,None,r["completion"])=="correct"
    assert classify(r,None,"\x60\x60\x60json\n"+r["completion"]+"\n\x60\x60\x60")=="wrapper_only"
    assert classify(r,None,"")=="empty"
    assert classify(r,None,"UNSUPPORTED")=="abstention"
    assert classify(r,None,"nonsense")=="invalid_json"
    assert classify(r,None,'{"answer":"3"}')=="wrong_schema"
    assert classify(r,None,'{"answer":"3","unit":"s"}')=="wrong_unit"
    assert classify(r,None,'{"answer":"bad","unit":"m"}')=="invalid_number"
    assert classify(r,None,'{"answer":"4","unit":"m"}')=="wrong_answer"
    with pytest.raises(ValueError):classify(r,None,"a"*8193)

def test_paired_cohort_and_no_promotion():
    _,_,heldout,_=curriculum()
    good={s:{r["id"]:r["completion"] for r in rows} for s,rows in heldout.items()}
    bad={s:{r["id"]:"" for r in rows} for s,rows in heldout.items()}
    result=report(heldout,bad,good)
    assert result["splits"]["validation"]["strict_after"]==10
    assert result["splits"]["transfer"]["strict_before"]==0
    assert result["splits"]["validation"]["transitions"]=={"empty -> correct":10}
    assert not result["promotion_allowed"] and not result["heldout_eligible_for_training"]
    with pytest.raises(ValueError):report(heldout,bad,{"validation":good["validation"],"transfer":{}})
