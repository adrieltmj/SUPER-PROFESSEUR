import asyncio
import pytest
from super_professeur.sapiens_failure_audit import diagnose
from super_professeur.sapiens_profile_holdout import run
from super_professeur.sapiens_specialist_live import MODEL,REVISION

ROWS=[{"question":"Add 2 and 3","answer":"#### 5"} for _ in range(50)]
class Fake:
    async def generate_profile(self,question,system_prompt,budget):
        return {"text":r"\boxed{2} then \boxed{5}","stop_reason":"eos","generated_tokens":8,
                "provider":MODEL+"@"+REVISION,"budget":budget}

def test_diagnostic_does_not_change_score():
    report=asyncio.run(run(Fake(),ROWS))
    r=diagnose(report,ROWS)
    assert r["official_correct"]==0 and r["categories"]=={"multiple_boxes":24}
    assert r["new_inference_calls"]==0 and not r["official_score_changed"]

def test_tampered_report():
    report=asyncio.run(run(Fake(),ROWS))
    report["records"][0]["expected"]="999"
    with pytest.raises(ValueError):diagnose(report,ROWS)
