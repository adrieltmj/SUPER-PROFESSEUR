import pytest
from super_professeur import sapiens_v4_selection as s
from super_professeur.sapiens_training import score


def report(rows,choose):
    records=[]
    for row in rows:
        output=row["chosen"] if choose(row) else row["rejected"]
        records.append({"id":row["id"],"family":row["family"],"language":row["language"],
                        "completed":True,"output":output,**score(output,row)})
    return {"records":records,"total":len(records),"completed":len(records),
            "correct":sum(r["correct"] for r in records),
            "candidates":sum(r["candidate"] for r in records),
            "exact_expressions":sum(r["exact_expression"] for r in records)}


@pytest.fixture(scope="module")
def rows():
    return s.generate()["validation"]


def test_balance_beats_language_bias(rows):
    english=report(rows,lambda r:r["language"]=="en")
    balanced=report(rows,lambda r:r["sign"]==1)
    assert english["correct"]==balanced["correct"]==64
    assert s.rank(s.metrics(balanced,rows))>s.rank(s.metrics(english,rows))


def test_selection_stops_without_improvement():
    sel=s.Selector(272)
    poor=report(sel.rows,lambda r:False)
    good=report(sel.rows,lambda r:r["sign"]==1)
    assert sel.observe(0,poor)["best_step"]==0
    assert sel.observe(32,good,"a"*64)["best_step"]==32
    assert not sel.observe(64,good,"b"*64)["stop"]
    assert not sel.observe(96,poor,"c"*64)["stop"]
    assert sel.observe(128,good,"d"*64)["stop"]
    assert sel.report()["best"]["adapter_sha256"]=="a"*64
    assert not sel.report()["automatic_promotion"]
    with pytest.raises(ValueError):sel.observe(160,good,"e"*64)


def test_baseline_ties_and_final_partial_interval():
    sel=s.Selector(33)
    poor=report(sel.rows,lambda r:False)
    sel.observe(0,poor)
    sel.observe(32,poor,"a"*64)
    assert sel.observe(33,poor,"b"*64)["stop"]
    assert sel.report()["best"]["step"]==0
    assert sel.report()["best"]["adapter_sha256"] is None


def test_reject_invalid_schedule_and_evidence():
    sel=s.Selector(64)
    good=report(sel.rows,lambda r:True)
    with pytest.raises(ValueError):sel.observe(32,good,"a"*64)
    with pytest.raises(ValueError):sel.observe(0,good,"a"*64)
    bad={**good,"completed":127}
    with pytest.raises(ValueError):sel.observe(0,bad)
    sel.observe(0,good)
    with pytest.raises(ValueError):sel.observe(32,good,"bad")
    with pytest.raises(ValueError):sel.observe(64,good,"b"*64)
    assert len(sel.history)==1
