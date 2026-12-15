import pytest
from super_professeur.sapiens_multitask_gpu import configuration,encode,audit,paired,run

class Tokenizer:
    eos_token_id=99
    def apply_chat_template(self,messages,**kw):return [1,2,3]
    def encode(self,text,**kw):return [4]*len(text)

def test_encode():
    c=configuration()
    x,y=encode(Tokenizer(),{"prompt":"q","completion":"abc"},c)
    assert x==[1,2,3,4,4,4,99] and y==[-100,-100,-100,4,4,4,99]
    with pytest.raises(ValueError):encode(Tokenizer(),{"prompt":"q","completion":"a"*256},c)
    with pytest.raises(ValueError):configuration(batch=True)

def test_audit():
    r={"source":"indexed","prompt":"q","completion":"a"}
    data={s:[r] for s in ("train","validation","transfer")}
    encoded,report=audit(Tokenizer(),data,configuration())
    assert len(encoded)==1
    assert report["splits"]["transfer"]["indexed"]["max_target"]==2
    assert not report["evaluation_used_for_gradient"]

def test_paired():
    def fake(split,outputs):
        return {"records":[{"id":str(i),"correct":x} for i,x in enumerate(outputs)],"correct":sum(outputs),
                "total":4,"sources":{"test":{"correct":sum(outputs),"total":4}}}
    b={k:[True,True,True,False] for k in ("validation","transfer")}
    assert paired(b,b,fake)["internal_gate_passed"]
    a={k:[True,True,False,True] for k in b}
    assert not paired(b,a,fake)["internal_gate_passed"]
    assert not paired(b,b,fake)["external_quality_gate_passed"]

def test_opt_in(tmp_path):
    with pytest.raises(ValueError):run(configuration(),tmp_path/"pilot")

def test_audit_reports_example_and_lengths():
    row={"id":"example-1","source":"deep","prompt":"q","completion":"a"*256}
    with pytest.raises(ValueError,match=r"split=transfer, source=deep, id=example-1:.*prompt=3, target=257"):
        audit(Tokenizer(),{"transfer":[row]},configuration())
