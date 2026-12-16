import pytest
from super_professeur.sapiens_curriculum import digest
from super_professeur.sapiens_v4_selection import Selection,STRATA

def fixture():
    rows=[]
    for s in STRATA:
        for lang in ("en","fr"):
            for i in range(2):
                q=f"Development {s} {lang} {i}"
                r={"split":"development","stratum":s,"language":lang,"group":q,
                   "question":q,"prompt":q,"kind":"exact","expected":"YES","critical":i==0}
                r["id"]=digest(r);rows.append(r)
    return rows

def report(rows,h,wrong):
    return {"suite_sha256":digest(rows),"adapter_sha256":h,"records":[
        {"id":r["id"],"completed":True,"output":"NO" if i in wrong else "YES"} for i,r in enumerate(rows)]}

def test_gain_selected_and_regression_rejected():
    rows=fixture();s=Selection(rows,digest(rows),{"excluded training"})
    assert s.observe(0,"a"*64,report(rows,"a"*64,{0,1,2}))["improved"]
    assert not s.observe(52,"b"*64,report(rows,"b"*64,{3}))["improved"]
    assert s.observe(104,"c"*64,report(rows,"c"*64,{1}))["improved"]
    assert s.manifest()["selected_step"]==104
    assert s.verify_restored("c"*64)
    with pytest.raises(ValueError):s.verify_restored("b"*64)

def test_rollback_ties_and_patience():
    rows=fixture();s=Selection(rows,digest(rows),{"excluded"})
    s.observe(0,"a"*64,report(rows,"a"*64,set()))
    assert not s.observe(52,"b"*64,report(rows,"b"*64,set()))["halt"]
    assert s.observe(104,"c"*64,report(rows,"c"*64,{0}))["halt"]
    assert s.manifest()["baseline_retained"]
    with pytest.raises(ValueError):s.observe(156,"d"*64,report(rows,"d"*64,set()))

def test_invalid_evidence():
    rows=fixture()
    with pytest.raises(ValueError):Selection(rows,digest(rows),{rows[0]["prompt"].casefold()})
    s=Selection(rows,digest(rows),{"excluded"})
    r=report(rows,"a"*64,set());r["records"][0]["completed"]=False
    with pytest.raises(ValueError):s.observe(0,"a"*64,r)
    with pytest.raises(ValueError):s.observe(52,"a"*64,report(rows,"a"*64,set()))
