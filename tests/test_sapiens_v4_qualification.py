import pytest
from super_professeur.sapiens_curriculum import digest
from super_professeur.sapiens_v4_selection import STRATA
from super_professeur.sapiens_v4_qualification import compare_final

def fixture():
    rows=[]
    for s in STRATA:
        for lang in ("en","fr"):
            for i in range(6):
                q=f"Final {s} {lang} {i}"
                r={"split":"final","stratum":s,"language":lang,"group":f"{s}-{lang}-{i//3}",
                   "question":q,"prompt":q,"kind":"exact","expected":"YES","critical":i==0}
                r["id"]=digest(r);rows.append(r)
    return rows

def obs(rows,h,wrong):
    return {"suite_sha256":digest(rows),"adapter_sha256":h,"records":[
        {"id":r["id"],"completed":True,"output":"NO" if i in wrong else "YES"} for i,r in enumerate(rows)]}

def test_strict_improvement():
    rows=fixture();a="a"*64;b="b"*64
    result=compare_final(rows,obs(rows,a,{0,1}),obs(rows,b,set()),a,b,digest(rows))
    assert all(result["checks"].values()) and result["gained"]==2 and result["lost"]==0

def test_regression_even_with_net_gain():
    rows=fixture();a="a"*64;b="b"*64
    result=compare_final(rows,obs(rows,a,{0,1,2}),obs(rows,b,{3}),a,b,digest(rows))
    assert result["checks"]["strict_gain"] and not result["checks"]["no_previous_correct_loss"]

def test_baseline_rollback_not_qualification():
    rows=fixture();a="a"*64
    report=obs(rows,a,set())
    result=compare_final(rows,report,report,a,a,digest(rows))
    assert not result["checks"]["new_adapter"] and not result["checks"]["strict_gain"]

def test_invalid_or_incomplete_evidence():
    rows=fixture();a="a"*64;b="b"*64
    r=obs(rows,b,set());r["records"][0]["completed"]=False
    with pytest.raises(ValueError):compare_final(rows,obs(rows,a,set()),r,a,b,digest(rows))
    with pytest.raises(ValueError):compare_final(rows,obs(rows,a,set()),obs(rows,b,set()),a,b,"0"*64)
