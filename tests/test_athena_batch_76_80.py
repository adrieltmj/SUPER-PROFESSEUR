import asyncio
import pytest
from super_professeur.athena_tutor import learning_plan,tutor
from super_professeur.athena_multimodal import speech_text,transcript,table_lesson
from super_professeur.contracts import ModelResponse

def test_plan():
    class A:
        def profile(self,owner):
            assert owner==7
            return {"scope":"practice","skills":[
                {"skill":"energy","title":"Energy","prerequisites_ready":False},
                {"skill":"arithmetic","title":"Arithmetic","prerequisites_ready":True,
                 "review_due":True,"signal":"practice_needed","attempts_recent":2,"distinct_correct":2}]}
    r=learning_plan(A(),7,20)
    assert r["activities"][0]["skill"]=="arithmetic" and r["activities"][0]["level"]==2
    assert sum(x["minutes"] for x in r["activities"])==20
    assert not r["intelligence_measured"]

def test_tutor():
    class P:
        async def generate(self,request):return ModelResponse("2","fake")
    inputs={"mass":"2","velocity":"3"}
    r=asyncio.run(tutor("kinetic_energy",inputs,provider=P(),allow_model=True))
    assert r["answer"] is None and r["model_status"]=="bounded_selection"
    assert asyncio.run(tutor("kinetic_energy",inputs,"worked_example"))["answer"]=="9"

def test_media():
    assert table_lesson("mass\n1\n3")["activities"][0]["answer"]=="2"
    r=speech_text("Bonjour. "*100)
    assert len(r["segments"])>1 and not r["audio_generated"]
    with pytest.raises(ValueError):speech_text("<speak>test</speak>")
    with pytest.raises(ValueError):transcript("test")
    assert not transcript("test",confirmed=True)["audio_recognition_performed"]
