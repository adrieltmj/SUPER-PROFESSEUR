import pytest
from super_professeur.sapiens_curriculum import digest
from super_professeur.sapiens_v4_selection import STRATA
from super_professeur.sapiens_v5_selection import Selection

BASE="a"*64
BEST="b"*64
BAD="c"*64

def fixture():
    rows=[]
    for s in STRATA:
        for lang in ("en","fr"):
            for n in range(2):
                q=f"V5 selector test fixture {s} {lang} {n}"
                r={"split":"development","stratum":s,"language":lang,"group":digest([s,lang]),
                   "kind":"exact","critical":s=="direct","question":q,"prompt":q,"expected":"YES"}
                r["id"]=digest(r);rows.append(r)
    return rows

def report(rows,sha,good):
    return {"suite_sha256":digest(rows),"adapter_sha256":sha,
            "records":[{"id":r["id"],"completed":True,"output":"YES" if i in good else "NO"} for i,r in enumerate(rows)]}

def steps(c,start):
    for i in range(start,start+46):c.rate(i)
    return [1.0]*46

def test_protect_newly_acquired_cases_and_restore():
    rows=fixture();c=Selection(rows,digest(rows),BASE,{"reserved final fixture"})
    with pytest.raises(ValueError):c.rate(1)
    c.observe(0,BASE,report(rows,BASE,{0}))
    e=c.observe(46,BEST,report(rows,BEST,{0,1}),steps(c,1))
    assert e["selected"] and e["selected_step"]==46
    e=c.observe(92,BAD,report(rows,BAD,{0,2,3,4}),steps(c,47))
    assert e["baseline_correct_losses"]==0 and e["best_correct_losses"]==1
    assert not e["selected"] and e["rate_decision"]["restore_best"]
    with pytest.raises(ValueError):c.rate(93)
    with pytest.raises(ValueError):c.acknowledge_restore(BAD,True)
    c.acknowledge_restore(BEST,True)
    e=c.observe(138,BEST,report(rows,BEST,{0,1}),steps(c,93))
    assert e["rate_decision"]["halt"]
    assert not c.manifest()["selection_complete"]
    c.acknowledge_restore(BEST)
    assert c.manifest()["selection_complete"]
    assert c.manifest()["selected_step"]==46

def test_invalid_baseline_and_final_overlap():
    rows=fixture()
    with pytest.raises(ValueError):Selection(rows,digest(rows),BASE,{rows[0]["prompt"]})
    c=Selection(rows,digest(rows),BASE,{"reserved final fixture"})
    with pytest.raises(ValueError):c.observe(0,BAD,report(rows,BAD,{0}))
    c.observe(0,BASE,report(rows,BASE,{0}))
    losses=steps(c,1)
    with pytest.raises(ValueError):c.observe(46,BASE,report(rows,BASE,{0,1}),losses)
    with pytest.raises(ValueError):c.observe(46,BEST,report(rows,BEST,{0,1}),[float("nan")]*46)
    assert c.observe(46,BEST,report(rows,BEST,{0,1}),losses)["selected"]
