from super_professeur.sapiens_knowledge_diagnostic import choice, paired_choice, summarize, lexical_margin
from super_professeur.sapiens_knowledge_pilot import build_data
from super_professeur.knowledge import SEEDS

def test_mirrored_choice_removes_fixed_position_bias():
    assert paired_choice(4,2)==("A","B")
    assert paired_choice(2,4)==("B","A")
    assert paired_choice(4,4)==(None,None)
    assert paired_choice(0.04,-0.04)==(None,None)
    assert choice(float("nan")) is None

def test_diagnostic_counts_raw_and_enforced_symmetry_separately():
    _,sets,_=build_data()
    rows=sets["test_selection"]
    result=summarize(rows,lambda row:4 if row["chosen"]=="A" else 2)
    assert result["pairs"]==27 and result["raw_same_letter"]==27
    assert result["raw_both_correct"]==0
    assert result["symmetrized_correct"]==27
    assert result["symmetrized_abstains"]==0

def test_lexical_baseline_is_order_equivariant():
    _,sets,_=build_data()
    docs={d.id:d for d in SEEDS}
    for a,b in zip(sets["test_selection"][::2],sets["test_selection"][1::2]):
        assert lexical_margin(a,docs)==-lexical_margin(b,docs)
