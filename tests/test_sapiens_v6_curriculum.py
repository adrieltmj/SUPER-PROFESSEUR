import pytest
from super_professeur.sapiens_v6_curriculum import Curriculum,sources,simulate,level,skill
from super_professeur.sapiens_curriculum import digest

def feedback(batches,wrong=False):
    lookup={r["id"]:r for r in sources()["corrective"]};rows=[]
    for b in batches:
        rows.extend(sorted((lookup[x["id"]] for x in b if x["source"]=="corrective"),key=lambda r:r["language"]))
    return {"suite_sha256":digest(rows),"adapter_sha256":"a"*64,"records":[{"id":r["id"],"completed":True,"output":"UNSUPPORTED" if wrong else r["chosen"]} for r in rows]}

def test_replacement_budget():
    s=sources()
    assert len(s["corrective"])==368
    assert sum(r["kind"]=="method" for r in s["corrective"])==320
    assert sum(map(len,s.values()))==736

def test_no_unconditional_progression():
    bad=simulate(True)
    good=simulate()
    assert bad["stop_reason"]=="insufficient_unlocked_examples"
    assert not any(b["advances"] for b in bad["history"])
    assert all(b["correct"]==0 for b in bad["history"])
    assert good["steps_planned_and_observed"]>=bad["steps_planned_and_observed"]
    assert good["steps_planned_and_observed"]<=184
    assert all(b["correct"]==b["total"] for b in good["history"])
    assert any(b["advances"] for b in good["history"])

def test_rollback_and_atomic_feedback():
    c=Curriculum();b=c.next_block();r=feedback(b)
    before=c.manifest()
    with pytest.raises(ValueError):c.observe({**r,"records":r["records"][:-1]},"a"*64)
    assert c.manifest()==before
    c.observe(r,"b"*64)
    m=c.manifest()
    assert m["history"][-1]["rollback"]
    assert all(e["total"]==0 for s in m["skills"] for e in s["evidence"])
    assert m["remaining_corrective"]==352
    next_b=c.next_block()
    assert not ({(x["source"],x["id"]) for y in b for x in y}&{(x["source"],x["id"]) for y in next_b for x in y})
