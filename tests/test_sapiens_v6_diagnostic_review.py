import pytest
from super_professeur.sapiens_curriculum import digest
from super_professeur.sapiens_v6_diagnostic_review import components,bridge,analyze_methods
from super_professeur.sapiens_v6_retention import probes
from super_professeur.sapiens_v6_experiment import experiment
from super_professeur.sapiens_v6_methods import grade_method

def test_decompose_without_inflating_strict_score():
    row=probes()[0]
    good=components(row,row["chosen"])
    assert good["strict_correct"] and good["expression_result_correct"]
    bare=components(row,row["expression"])
    assert bare["category"]=="numeric_expression_but_missing_format"
    assert bare["expression_result_correct"] and not bare["strict_correct"]
    assert components(row,"N999")["category"]=="invalid_expression"

def test_complete_report_only():
    rows=probes();h="a"*64
    r={"adapter_sha256":h,"suite_sha256":digest(rows),"records":[{"id":x["id"],"completed":True,"output":x["expression"]} for x in rows]}
    result=analyze_methods(r,h)
    assert result["categories"]=={"numeric_expression_but_missing_format":20}
    assert result["strict_summary"]["correct"]==0
    r["records"].pop()
    with pytest.raises(ValueError):analyze_methods(r,h)

def test_bridge_isolated_and_balanced():
    old=digest(experiment());r=bridge();rows=r["rows"];m=r["manifest"]
    assert 16<=len(rows)<=64 and m["languages"]["en"]==m["languages"]["fr"]
    assert len({x["id"] for x in rows})==len(rows)
    assert all(x["split"]=="train" and grade_method(x,x["chosen"])["correct"] for x in rows)
    assert all(not grade_method(x,x["rejected"])["answer_correct"] for x in rows if "rejected" in x)
    assert m["new_tokenizer_preflight_required"] and not m["training_authorized"]
    assert old==digest(experiment())
