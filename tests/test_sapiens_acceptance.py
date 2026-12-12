import asyncio
import pytest
from super_professeur.sapiens_acceptance import tasks,assess
from super_professeur.sapiens_cpu import CPUModel
from super_professeur.providers import ProviderError
from super_professeur.contracts import ModelResponse
from super_professeur.storage import Store
from super_professeur.knowledge import Knowledge

def test_seeded_tasks():
    assert tasks(1)==tasks(1) and tasks(1)!=tasks(2)
    assert len(tasks(1))==6

def test_model_allowlist():
    with pytest.raises(ValueError): CPUModel("unknown","a"*40)
    with pytest.raises(ValueError): CPUModel("HuggingFaceTB/SmolLM2-135M-Instruct","main")

def test_quality_report_distinct_from_inference(tmp_path):
    class Wrong:
        async def generate(self,request):
            return ModelResponse("wrong","fake")
    store=Store(str(tmp_path/"eval.sqlite3"));store.initialize()
    k=Knowledge(store);k.initialize()
    r=asyncio.run(assess(Wrong(),k,1))
    assert r["inference_completed"]==6 and r["answers_passed"]==0 and r["plans_passed"]==0
    assert not r["general_intelligence_certified"]

def test_unavailable_model_not_counted(tmp_path):
    class Offline:
        async def generate(self,request):
            raise ProviderError("offline")
    store=Store(str(tmp_path/"eval.sqlite3"));store.initialize()
    k=Knowledge(store);k.initialize()
    r=asyncio.run(assess(Offline(),k,1))
    assert r["inference_completed"]==0 and r["plans_passed"]==0
