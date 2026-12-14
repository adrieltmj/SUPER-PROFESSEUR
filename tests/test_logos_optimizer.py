import asyncio
from types import SimpleNamespace
import pytest
from super_professeur.logos_teacher import pack_curriculum, verified_examples
from super_professeur.logos_neural import evaluate, paired
from super_professeur.logos_optimizer import compare_reports

class Student:
    def __init__(self,split,n):
        rows=verified_examples(pack_curriculum()[split],split)
        self.answers={r["prompt"]:r["expected"] if i<n else "wrong" for i,r in enumerate(rows)}
    async def generate(self,request):
        return SimpleNamespace(text=self.answers[request.instruction])

def report(strategy,n,tokens,seconds):
    result={"model":"test","revision":"test","device":"cuda","training_performed":True,
            "automatic_promotion":False,
            "manifest":{"strategy":strategy,"held_out_used":False,"examples":32,
                        "input_tokens":tokens,"supervised_tokens":tokens//2,
                        "token_budget":16384,"max_length":512},
            "training":{"weights_changed":True,"base_unchanged":True,"examples":32,
                        "epochs":1,"optimizer_steps":8,"base_before_sha256":"a"*64,"adapter_before_sha256":"b"*64},
            "timing":{"training_seconds":seconds/2,"pilot_seconds":seconds}}
    for split,key in (("validation","development"),("transfer","transfer")):
        _,before=asyncio.run(evaluate(Student(split,10),split))
        _,after=asyncio.run(evaluate(Student(split,n),split))
        result[key]={"before":before,"after":after,"comparison":paired(before,after)}
    return result

def test_matched_comparison():
    r=compare_reports(report("adaptive",30,1000,60),report("uniform",25,1200,90),0.59)
    assert r["adaptive_minus_uniform_transfer_correct"]==5
    assert r["adaptive_minus_uniform_input_tokens"]==-200
    assert r["adaptive"]["net_gain_per_1000_input_tokens"]==20
    assert r["adaptive"]["estimated_pilot_compute_usd"]==pytest.approx(0.59/60)
    assert not r["actual_billing_verified"]
    assert not r["automatic_promotion"]

@pytest.mark.parametrize("mutation",["baseline","score","timing","budget","device"])
def test_reject_unmatched_or_invalid(mutation):
    a,b=report("adaptive",30,1000,60),report("uniform",25,1200,90)
    if mutation=="baseline":
        b["training"]["adapter_before_sha256"]="c"*64
    elif mutation=="score":
        a["transfer"]["after"]["records"][0]["correct"]=False
    elif mutation=="timing":
        a["timing"]["pilot_seconds"]=float("nan")
    elif mutation=="budget":
        b["manifest"]["token_budget"]=20000
    else:
        b["device"]="cpu"
    with pytest.raises(ValueError):
        compare_reports(a,b,0.59)

def test_cpu_without_price():
    a,b=report("adaptive",30,1000,60),report("uniform",25,1200,90)
    a["device"]=b["device"]="cpu"
    assert compare_reports(a,b)["adaptive"]["estimated_pilot_compute_usd"] is None
    with pytest.raises(ValueError):
        compare_reports(a,b,0.59)
