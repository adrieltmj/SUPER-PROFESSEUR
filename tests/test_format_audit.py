import asyncio
import pytest
from super_professeur.sapiens_format_audit import boxed_number,regrade
from super_professeur.sapiens_paired_reasoning import compare
from super_professeur.sapiens_profile_holdout import run
from super_professeur.sapiens_neural_profile import evaluate
from super_professeur.sapiens_specialist_live import MODEL,REVISION

@pytest.mark.parametrize("text,expected",[
(r"Therefore, the answer is \(\boxed{5}\) kg.",5),
("\\[\n\\boxed{5}\n\\]",5),
(r"Thus, \[ \boxed{5} \]",5),
(r"The result is \boxed{5} items.",5),
(r"\boxed{5} or 6",None),
(r"\boxed{5} is wrong.",None),
(r"\boxed{5} but uncertain.",None),
(r"\boxed{5} then \boxed{6}",None),
(r"\[\boxed{5}",None),
("\\boxed{5}\n\nThis is wrong.",None),
(r"\boxed{5} and 7",None)])
def test_box(text,expected):
    assert boxed_number(text)==expected

ROWS=[{"question":"Add 2 and 3","answer":"SECRET_REFERENCE #### 5"} for _ in range(50)]
class Fake:
    def __init__(self,answer):self.answer=answer
    async def generate_profile(self,question,system_prompt,budget):
        assert "SECRET_REFERENCE" not in question+system_prompt
        return {"text":self.answer,"stop_reason":"eos","generated_tokens":8,
                "provider":MODEL+"@"+REVISION,"budget":budget}

def test_regrade_does_not_promote():
    report=asyncio.run(run(Fake(r"The result is \boxed{5} items."),ROWS))
    r=regrade(report,ROWS)
    assert r["official_correct"]==0 and r["experimental_correct"]==24
    assert not r["official_gate_passed"] and not r["official_score_changed"]

def test_paired_comparison_same_grader():
    baseline=asyncio.run(evaluate(Fake("4"),ROWS))
    baseline.update(model=MODEL,revision=REVISION)
    r=asyncio.run(compare(Fake("5"),baseline,ROWS))
    assert r["old_same_grader"]==0 and r["new_same_grader"]==12
    assert r["development_improvement"] and not r["independent_quality_gate_passed"]

def test_format_only_no_gain():
    baseline=asyncio.run(evaluate(Fake(r"The result is \boxed{5} items."),ROWS))
    baseline.update(model=MODEL,revision=REVISION)
    r=asyncio.run(compare(Fake("5"),baseline,ROWS))
    assert r["old_same_grader"]==r["new_same_grader"]==12
    assert not r["development_improvement"]
