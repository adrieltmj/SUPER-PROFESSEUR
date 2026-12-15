import pytest
from super_professeur.sapiens_training import score
from super_professeur.sapiens_adapter_comparison import suites, paired_metrics, compare_adapters


@pytest.fixture(scope="module")
def cases():
    return suites()


def report(rows, n, invalid=False):
    records=[]
    for i,row in enumerate(rows):
        text=row["chosen"] if i<n else ("invalid" if invalid else row["rejected"])
        records.append({"id":row["id"],"family":row["family"],"language":row["language"],
                        "completed":True,"output":text,**score(text,row)})
    return {"total":len(rows),"completed":len(rows),"records":records,
            "correct":sum(r["correct"] for r in records),
            "candidates":sum(r["candidate"] for r in records),
            "exact_expressions":sum(r["exact_expression"] for r in records)}


def test_equal_suites(cases):
    assert len(cases)==4 and all(len(v)==48 for v in cases.values())
    assert len({r["id"] for rows in cases.values() for r in rows})==192


def test_format_and_accuracy_distinguished(cases):
    rows=cases["fresh_validation"]
    result=paired_metrics(report(rows,10,True),report(rows,10),rows)
    assert result["gains"]==result["losses"]==0
    assert result["v2"]["valid_plans"]==48
    assert result["v2"]["incorrect_valid_plans"]==38


def test_improvement_never_qualifies(cases):
    before={k:report(v,10) for k,v in cases.items()}
    after={k:report(v,40) for k,v in cases.items()}
    result=compare_adapters(before,after,cases)
    assert result["comparison_passed"]
    assert not result["independent_qualification"]
    assert not result["automatic_promotion"]


def test_retention_regression_blocks(cases):
    before={k:report(v,10) for k,v in cases.items()}
    after={k:report(v,40) for k,v in cases.items()}
    after["historical_transfer"]=report(cases["historical_transfer"],9)
    assert not compare_adapters(before,after,cases)["comparison_passed"]


def test_tampered_report_rejected(cases):
    rows=cases["fresh_transfer"]
    old=report(rows,10)
    new=report(rows,40)
    new["correct"]=48
    with pytest.raises(ValueError):
        paired_metrics(old,new,rows)
