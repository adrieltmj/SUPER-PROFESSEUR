import pytest
from super_professeur.sapiens_v4_error_audit import transitions,concentration

def row(i,c):return {"id":str(i),"correct":c,"completed":True}

def test_paired_transitions():
    assert transitions([row(i,c) for i,c in enumerate([True,True,False,False])],
                       [row(i,c) for i,c in enumerate([True,False,True,False])])=={"kept":1,"lost":1,"gained":1,"still_wrong":1}

def test_reject_misaligned_and_incomplete():
    with pytest.raises(ValueError):transitions([row(0,True)],[row(1,True)])
    with pytest.raises(ValueError):transitions([row(0,True)],[{**row(0,True),"completed":False}])
    with pytest.raises(ValueError):transitions([row(0,True)],[])
    with pytest.raises(ValueError):transitions([row(0,True)],[row(0,1)])

def test_concentration_normalizes_without_exporting_answers():
    result=concentration([{"completed":True,"output":x} for x in [" YES ","yes","No","sensitive case text"]])
    assert result["yes_count"]==2 and result["most_common_count"]==2
    assert result["distinct_normalized_outputs"]==3 and result["no_count"]==1
    assert "sensitive case text" not in str(result)
    with pytest.raises(ValueError):concentration([{"completed":False,"output":""}])
