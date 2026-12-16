import pytest
from super_professeur.sapiens_v5_error_audit import transitions

def test_paired_regressions():
    rows=[{"id":str(i),"stratum":"science","language":"fr"} for i in range(4)]
    before={"0":True,"1":True,"2":False,"3":False}
    after={"0":True,"1":False,"2":True,"3":False}
    x=transitions(rows,before,after)
    assert x["lost_ids"]==["1"] and x["gained_ids"]==["2"]
    assert x["strata"]==[{"stratum":"science","language":"fr","retained":1,"lost":1,"gained":1,"persistent_error":1}]
    with pytest.raises(ValueError):transitions(rows,before,{"0":True})
    with pytest.raises(ValueError):transitions(rows,before,{**after,"0":1})
