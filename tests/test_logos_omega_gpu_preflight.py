from super_professeur.logos_omega_gpu_preflight import preflight
from super_professeur.logos_omega_gpu_diagnostic import MODEL,REVISION,MAX_OUTPUT,gate
from super_professeur.logos_omega_pretrained_pilot import partitions
from super_professeur.logos_omega_foundation import digest
from super_professeur.logos_omega_stronger_base import score
import pytest

class Tokenizer:
    eos_token_id=2
    def apply_chat_template(self,*args,**kwargs):return [3,4,5]
    def encode(self,*args,**kwargs):return [6,7]

def evidence():
    groups=partitions()
    rows=[{"partition":p,"id":r["id"],"raw":"","generated_tokens":0,"hit_token_cap":False} for p,rs in groups.items() for r in rs]
    metrics={p:score(rs,[r for r in rows if r["partition"]==p]) for p,rs in groups.items()}
    return rows,{"model":MODEL,"revision":REVISION,"protocol":"omega-gpu-384-v1","max_output_tokens":MAX_OUTPUT,"partition_sha256":digest(groups),"device":"cuda","training_performed":False,"metrics":metrics,"token_cap_hits":{p:0 for p in groups},"eligible_for_pilot_review":gate(metrics)}

def test_preflight_counts_tokens_but_never_admits_model():
    rows,report=evidence()
    r=preflight(rows,report,Tokenizer())
    assert r["input_tokens"]==432
    assert r["supervised_tokens"]==216
    assert r["examples"]==72
    assert not r["ready_to_train"]
    assert not r["training_performed"]

def test_preflight_rejects_oversize_examples():
    class TooLong(Tokenizer):
        def encode(self,*args,**kwargs):return [6]*512
    rows,report=evidence()
    with pytest.raises(ValueError):preflight(rows,report,TooLong())

def test_balanced_v2_preflight_matches_frozen_recipe():
    from super_professeur.logos_omega_gpu_balanced import balanced_selection
    rows,report=evidence()
    r=preflight(rows,report,Tokenizer(),recipe="balanced-v2")
    selection=balanced_selection()
    assert r["recipe"]=="balanced-v2"
    assert r["learning_rate"]==2e-5
    assert r["curriculum_sha256"]==selection["curriculum_sha256"]
    assert [v["id"] for v in r["examples_tokenized"]]==[v["id"] for v in selection["rows"]]
    assert r["input_tokens"]==432 and r["supervised_tokens"]==216
    assert r["reference_completion_tolerant_correct"]==72
    assert not r["ready_to_train"]
    with pytest.raises(ValueError):preflight(rows,report,Tokenizer(),recipe="unapproved")

def test_anchored_v3_preflight_matches_final_recipe():
    from super_professeur.logos_omega_gpu_anchored import anchored_selection
    rows,report=evidence()
    r=preflight(rows,report,Tokenizer(),recipe="anchored-v3")
    s=anchored_selection()
    assert r["examples"]==144 and r["input_tokens"]==864
    assert r["supervised_tokens"]==432 and r["kl_weight"]==1.0
    assert r["reference_completion_tolerant_correct"]==144
    assert r["curriculum_sha256"]==s["curriculum_sha256"]
    assert not r["ready_to_train"]
