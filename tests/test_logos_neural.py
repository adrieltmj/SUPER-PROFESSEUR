import asyncio
from types import SimpleNamespace
import pytest
from super_professeur.logos_neural import extract_answer,evaluate,training_inputs,paired
from super_professeur.logos_teacher import pack_curriculum,verified_examples

class TinyTokenizer:
    eos_token_id=2
    def apply_chat_template(self,messages,tokenize,add_generation_prompt):
        assert tokenize and add_generation_prompt
        return [3]+[ord(c)+10 for c in messages[0]["content"]]+[4]
    def encode(self,text,add_special_tokens):
        assert not add_special_tokens
        return [ord(c)+10 for c in text]

class Student:
    def __init__(self,split,correct):
        self.answers={r["prompt"]:r["expected"] if correct else "wrong"
                      for r in verified_examples(pack_curriculum()[split],split)}
    async def generate(self,request):
        return SimpleNamespace(text="Method. Answer: "+self.answers[request.instruction])

def test_extract():
    assert extract_answer("Méthode. Réponse : 3/4")=="3/4"
    assert extract_answer("Answer: 2\nAnswer: 3")=="3"
    assert extract_answer("9 J")=="9 J"
    assert extract_answer("x"*129)==""

def test_evaluate_and_pair():
    for split in ("validation","transfer"):
        predictions,before=asyncio.run(evaluate(Student(split,False),split))
        _,after=asyncio.run(evaluate(Student(split,True),split))
        assert len(predictions)==48
        assert paired(before,after)=={"before_correct":0,"after_correct":48,
                                     "gains":48,"regressions":0,"complete":True}
    with pytest.raises(ValueError):
        paired(before,{**after,"records":list(reversed(after["records"]))})

def test_train_inputs_match_existing_trainer():
    preds,_=asyncio.run(evaluate(Student("validation",False),"validation"))
    rows,manifest=training_inputs(TinyTokenizer(),preds,examples=16)
    assert len(rows)==16
    assert all(r["split"]=="train" and r["training_eligible"] for r in rows)
    assert manifest["examples"]==16
    assert not manifest["training_performed"]
    with pytest.raises(ValueError,match="Token budget"):
        training_inputs(TinyTokenizer(),preds,examples=16,token_budget=1)
    transfer,_=asyncio.run(evaluate(Student("transfer",True),"transfer"))
    with pytest.raises(ValueError):
        training_inputs(TinyTokenizer(),transfer)
