import pytest
from collections import Counter
from super_professeur.sapiens_curriculum import digest
from super_professeur.sapiens_v5_adaptive import AdaptiveSchedule,validate_new,tier

def fixture():
    rows=[]
    for lang in ("en","fr"):
        for i in range(184):
            q=f"V5 planner synthetic fixture {lang} {i}: is this a test record?"
            r={"split":"train","language":lang,"family":"a" if i%2 else "b","kind":"exact","question":q,"prompt":q,"chosen":"YES"}
            r["id"]=digest(r);rows.append(r)
    return rows

def observations(batches,rows,wrong_family=None):
    lookup={r["id"]:r for r in rows}
    result=[]
    for batch in batches:
        refs=[r for r in batch if r["source"]=="corrective"]
        refs.sort(key=lambda r:lookup[r["id"]]["language"])
        for ref in refs:
            row=lookup[ref["id"]]
            result.append({"id":row["id"],"completed":True,"output":"NO" if row["family"]==wrong_family else "YES"})
    return result

def test_complete_schedule_and_adaptation():
    rows=fixture();a=AdaptiveSchedule(rows);b=AdaptiveSchedule(rows)
    first=a.next_block();assert first==b.next_block()
    with pytest.raises(ValueError):a.next_block()
    with pytest.raises(ValueError):a.observe([])
    a.observe(observations(first,rows,"a"));b.observe(observations(first,rows,"b"))
    second=a.next_block();assert second!=b.next_block()
    seen=[r["id"] for batch in first+second for r in batch]
    a.observe(observations(second,rows))
    for _ in range(2):
        batches=a.next_block()
        assert all(sum(r["source"]=="corrective" for r in batch)==2 for batch in batches)
        seen.extend(r["id"] for batch in batches for r in batch)
        a.observe(observations(batches,rows))
    assert len(seen)==len(set(seen))==736
    assert a.manifest()["finished"]
    with pytest.raises(ValueError):a.next_block()

def test_invalid_corpus():
    rows=fixture();rows[1]=rows[0].copy()
    with pytest.raises(ValueError):validate_new(rows)
    assert tier({"kind":"rational","chosen":"1/3"})==2
    assert tier({"kind":"exact","chosen":"UNKNOWN"})==1
