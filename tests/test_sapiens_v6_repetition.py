import pytest
from super_professeur.sapiens_curriculum import digest
from super_professeur.sapiens_v6_methods import generate as methods
from super_professeur.sapiens_v6_repetition import generate,audit,wrong_completion,repetition_report

def test_negative_requires_wrong_executable_answer():
    row={"question":"A box has 5 packs of 3 items. How many items?","expected":"15"}
    assert wrong_completion(row,"N1*N2") is None
    assert wrong_completion(row,"N2*N1") is None
    assert wrong_completion(row,"N1+N2")=="EXPR: N1+N2\nANSWER: 8"
    assert wrong_completion(row,"N99*N2") is None
    assert wrong_completion(row,"N1/0") is None

def test_canonical_contrasts():
    rows=generate();result=audit(rows)
    assert 0<result["pairs"]<=320
    assert result["source_methods"]==320
    assert result["pairs"]+result["unpaired_methods"]==320
    assert result["equivalent_numeric_answers_rejected"] is False
    with pytest.raises(ValueError):audit(rows[:-1])

def test_conditional_repetition():
    rows=methods();h="a"*64
    report={"suite_sha256":digest(rows),"adapter_sha256":h,"records":[{"id":r["id"],"completed":True,"output":r["chosen"]} for r in rows]}
    good=repetition_report(rows,report,h)
    assert good["scores"]["correct"]==320
    assert good["multiplication_uses"]>0 and good["multiplication_wrong_uses"]==0
    assert good["collapsed_groups"]==0 and good["groups_with_distinct_reference_methods"]>0
    for r in report["records"]:r["output"]="EXPR: N1*N2\nANSWER: 0"
    bad=repetition_report(rows,report,h)
    assert bad["multiplication_uses"]==320
    assert bad["multiplication_wrong_uses"]>0 and bad["collapsed_groups"]>0
    report["records"][0]["id"]="wrong"
    with pytest.raises(ValueError):repetition_report(rows,report,h)
