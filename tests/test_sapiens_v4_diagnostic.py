import copy
from collections import Counter
import pytest
from super_professeur import sapiens_v4_diagnostic as diag
from super_professeur.sapiens_training import score


def test_matched_design_and_no_historical_reuse():
    groups=diag.generate()
    rows=diag.rows(groups)
    assert len(groups)==64 and len(rows)==256
    assert len({r["question"] for r in rows})==256
    history={r["question"] for g in (diag.v1,diag.v2,diag.v3)
             for rs in g().values() for r in rs}
    assert not history.intersection(r["question"] for r in rows)
    assert set(Counter((g["family"],g["language"],g["magnitude"]) for g in groups).values())=={8}
    for g in groups:
        assert {(c["wording"],c["sign"]) for c in g["cases"]}=={
            ("trained",1),("trained",-1),("heldout_v3",1),("heldout_v3",-1)}
        for sign in (1,-1):
            assert len({c["row"]["expected"] for c in g["cases"] if c["sign"]==sign})==1
    assert diag.generate()==groups


def report(groups,chosen):
    records=[]
    for g in groups:
        for c in g["cases"]:
            row=c["row"]
            output=row["chosen"] if chosen(c) else row["rejected"]
            records.append({"id":row["id"],"family":row["family"],"language":row["language"],
                            "completed":True,"output":output,**score(output,row)})
    return {"records":records,"total":len(records),"completed":len(records),
            "correct":sum(r["correct"] for r in records),
            "candidates":sum(r["candidate"] for r in records),
            "exact_expressions":sum(r["exact_expression"] for r in records)}


def test_matched_wording_summary_and_no_promotion():
    groups=diag.generate()
    result=diag.summarize(report(groups,lambda c:c["wording"]=="trained"),groups)
    assert len(result["cells"])==16
    assert all(v["total"]==16 for v in result["cells"].values())
    assert all(v["trained_only"]==v["total"]==16 for v in result["matched_wording"].values())
    assert not result["training_permitted"] and not result["automatic_promotion"]


def test_corrupt_report_and_noncanonical_groups_rejected():
    groups=diag.generate()
    evidence=report(groups,lambda c:True)
    evidence["records"][0]["correct"]=False
    with pytest.raises(ValueError):diag.summarize(evidence,groups)
    with pytest.raises(ValueError):diag.summarize(report(groups,lambda c:True),groups[:-1])
