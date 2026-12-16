import pytest
from super_professeur.sapiens_curriculum import digest
from super_professeur.sapiens_v5_audit import evidence
from super_professeur.sapiens_v5_qualification import compare_final,verified_members

def report(rows,sha,wrong=()):
    return {"suite_sha256":digest(rows),"adapter_sha256":sha,"records":[
      {"id":r["id"],"completed":True,"output":"UNSUPPORTED" if i in wrong else r.get("chosen",r["expected"])}
      for i,r in enumerate(rows)]}

def test_final_thresholds_and_regression():
    rows=evidence()["final"];h=digest(rows);a="a"*64;b="b"*64
    before=report(rows,a,{0,1});good=report(rows,b)
    result=compare_final(rows,before,good,a,b,h)
    assert all(result["checks"].values()) and result["gained"]==2
    bad=report(rows,b,{2})
    result=compare_final(rows,before,bad,a,b,h)
    assert result["lost"]==1 and not result["checks"]["no_previous_correct_loss"]
    assert not compare_final(rows,before,before,a,a,h)["checks"]["new_adapter"]
    with pytest.raises(ValueError):compare_final(rows,before,good,a,b,"c"*64)

def test_unverified_archive(tmp_path):
    p=tmp_path/"bad.zip";p.write_bytes(b"bad")
    with pytest.raises(ValueError):verified_members(p,"a"*64,("training.json",))
