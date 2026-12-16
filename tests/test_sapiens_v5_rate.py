import pytest
from super_professeur.sapiens_v5_rate import RateController,INITIAL_RATE,MIN_RATE

def block(c,start):
    return [c.rate(i) for i in range(start,start+46)]

def test_warmup_and_regression():
    c=RateController()
    rates=block(c,1)
    assert rates[0]==INITIAL_RATE/2 and rates[7]==INITIAL_RATE and rates[-1]==INITIAL_RATE
    with pytest.raises(ValueError):c.rate(47)
    e=c.observe(46,[1.0]*46,1,0,False)
    assert e["restore_best"] and e["reset_optimizer"] and not e["halt"]
    assert e["next_ceiling"]==INITIAL_RATE/2
    with pytest.raises(ValueError):c.rate(47)
    with pytest.raises(ValueError):c.acknowledge_restore("a"*64,"b"*64,True)
    with pytest.raises(ValueError):c.acknowledge_restore("a"*64,"a"*64,False)
    c.acknowledge_restore("a"*64,"a"*64,True)
    assert block(c,47)==[INITIAL_RATE/2]*46
    e=c.observe(92,[0.9]*46,0,0,False)
    assert e["halt"] and e["restore_best"]
    with pytest.raises(ValueError):c.rate(93)

def test_all_blocks_and_invalid_evidence():
    c=RateController()
    for start in (1,47,93,139):
        rates=block(c,start)
        assert all(MIN_RATE<=r<=INITIAL_RATE for r in rates)
        with pytest.raises(ValueError):c.observe(start+45,[float("nan")]*46,0,0,True)
        with pytest.raises(ValueError):c.observe(start+45,[1.0]*46,1,0,True)
        e=c.observe(start+45,[1.0]*46,0,0,True)
    assert e["halt"] and c.manifest()["final_restore_required"]
    assert len(c.manifest()["rates"])==184

def test_stagnation_resets_after_improvement():
    c=RateController()
    for start,improved in ((1,False),(47,True),(93,False),(139,True)):
        block(c,start)
        e=c.observe(start+45,[1.0]*46,0,0,improved)
        assert e["halt"]==(start==139)
