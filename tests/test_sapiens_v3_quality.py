from copy import deepcopy
import pytest

from super_professeur.sapiens_training import score
from super_professeur.sapiens_v3_quality import suites, metrics, compare


@pytest.fixture(scope="module")
def cases():
    return suites()


def make_report(rows, choose):
    records=[]
    for i,row in enumerate(rows):
        output=choose(i,row)
        completed=output is not None
        output=output if completed else ""
        records.append({"id":row["id"],"family":row["family"],"language":row["language"],
                        "completed":completed,"output":output,**score(output,row)})
    return {"records":records,"total":len(rows),
            **{name:sum(r[key] for r in records) for name,key in
               (("correct","correct"),("candidates","candidate"),
                ("exact_expressions","exact_expression"),("completed","completed"))}}


def reports(cases, choose):
    return {name:make_report(rows,choose) for name,rows in cases.items()}


def test_gate_accepts_ideal_synthetic_candidate(cases):
    old=reports(cases,lambda i,r:"UNSUPPORTED")
    new=reports(cases,lambda i,r:r["chosen"])
    result=compare(old,new)
    assert result["development_gate_passed"]
    assert not result["independent_qualification"]
    assert not result["automatic_promotion"]
    assert not result["baseline_provenance_verified"]
    assert result["suites"]["validation"]["after"]["pairs"]=={"total":48,"both_correct":48}


def test_subgroup_failure_hidden_by_mean(cases):
    old=reports(cases,lambda i,r:"UNSUPPORTED")
    new=reports(cases,lambda i,r:r["chosen"])
    rows=cases["transfer"]
    # 12 misses out of 48, all in a single family-language group.
    new["transfer"]=make_report(rows,lambda i,r:
        r["rejected"] if r["family"]=="sum_rates" and r["language"]=="fr" else r["chosen"])
    result=compare(old,new)
    assert result["checks"]["transfer_overall"]
    assert not result["checks"]["transfer_all_subgroups"]
    assert not result["checks"]["validation_transfer_gap"]
    assert not result["development_gate_passed"]


def test_contrast_pairs_detect_one_sided_answers(cases):
    rows=cases["validation"]
    report=make_report(rows,lambda i,r:r["chosen"] if i%2==0 else r["rejected"])
    m=metrics(report,rows)
    assert m["correct"]==48
    assert m["pairs"]=={"total":48,"both_correct":0}
    assert m["wrong_valid"]==48


def test_history_regression_rejected(cases):
    old=reports(cases,lambda i,r:r["chosen"] if i==0 else "UNSUPPORTED")
    new=reports(cases,lambda i,r:r["chosen"])
    new["v1_transfer"]=make_report(cases["v1_transfer"],lambda i,r:
                                   r["rejected"] if i==0 else r["chosen"])
    result=compare(old,new)
    assert not result["checks"]["v1_transfer_no_case_regression"]
    assert result["suites"]["v1_transfer"]["losses"]==1


def test_incomplete_provider_calls_and_corrupt_reports(cases):
    rows=cases["transfer"]
    report=make_report(rows,lambda i,r:None if i==0 else r["chosen"])
    assert metrics(report,rows)["provider_failure"]==1
    forged=deepcopy(report)
    forged["correct"]+=1
    with pytest.raises(ValueError):
        metrics(forged,rows)
    forged=deepcopy(report)
    forged["records"][1]["id"]="wrong"
    with pytest.raises(ValueError):
        metrics(forged,rows)


def test_missing_suite_rejected(cases):
    old=reports(cases,lambda i,r:"UNSUPPORTED")
    new=reports(cases,lambda i,r:r["chosen"])
    del new["v2_validation"]
    with pytest.raises(ValueError):
        compare(old,new)
