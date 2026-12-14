import copy
import hashlib
import json
from types import SimpleNamespace
import pytest
from super_professeur.logos_omega_data import audit,dataset,protected_keys
from super_professeur.logos_omega_system import diagnosis,select,neural_plan,explain,review_lesson,compare_mastery,checkpoint,restore_checkpoint
from super_professeur.logos_omega_reasoning import solve,verify
from super_professeur.logos_omega_foundation import suite,digest
from super_professeur.logos_omega_solver import solve as solve_text

class Tokenizer:
    eos_token_id=2
    pad_token_id=0
    def apply_chat_template(self,*args,**kw):return [1,3,4,5]
    def encode(self,text,**kw):return [6,7,8,9]

@pytest.fixture(scope="module")
def selection():
    return select({},budget=36)

def config(selection,tokenizer=None):
    return neural_plan(selection,model="HuggingFaceTB/SmolLM2-135M-Instruct",
        revision="a"*40,license="apache-2.0",tokenizer=tokenizer,rank=8)

def test_data_integrity():
    result=audit()
    assert result["examples"]>=14000
    assert len(result["by_cell"])==36
    assert result["unique_problems"]*2==result["examples"]
    assert result["protected_problem_overlap"]==0
    assert not result["training_performed"]

def test_adaptive_budget_and_holdout(selection):
    assert len(selection["rows"])==36
    assert len({(r["topic"],r["language"],r["level"]) for r in selection["rows"]})==36
    assert not ({r["canonical_problem_id"] for r in selection["rows"]}&protected_keys())
    replay=[selection["rows"][0]["id"]]
    next_selection=select({},budget=37,replay_ids=replay)
    assert next_selection["replay_examples"]==1 and next_selection["rows"][0]["id"]==replay[0]
    assert not next_selection["diagnosis"]["selection_uses_audit"]
    with pytest.raises(ValueError):
        select({suite()["audit"][0]["id"]:"1"},budget=36)

def test_neural_preflight_and_memory(selection,tmp_path):
    plan=config(selection,Tokenizer())
    assert plan["ready_to_execute"] and not plan["training_performed"]
    assert plan["input_tokens"]==36*9
    assert plan["supervised_tokens"]==36*5
    assert not config(selection)["ready_to_execute"]
    path=tmp_path/"manifest.json"
    sha=checkpoint(path,selection,plan)
    assert restore_checkpoint(path,sha)["plan"]==plan
    with pytest.raises(FileExistsError):
        checkpoint(path,selection,plan)
    with pytest.raises(ValueError):
        restore_checkpoint(path,"0"*64)
    forged=copy.deepcopy(selection)
    forged["rows"][0]["chosen"]="fabricated"
    forged["curriculum_sha256"]=digest(forged["rows"])
    with pytest.raises(ValueError,match="Unverified"):
        config(forged,Tokenizer())

def test_professor_hints_and_review():
    r=explain("energy of motion",language="en",level=2)
    assert r["status"]=="lesson"
    item=r["lessons"][0]
    assert "expected" not in item and "chosen" not in item
    assert not review_lesson(item["id"],"0 J")["correct"]
    assert explain("photosynthesis")["status"]=="unsupported"

def test_structured_proof():
    r=solve("linear_equation",[3,2,11])
    assert r["answer"]=="3" and verify("linear_equation",[3,2,11],r)
    r["steps"][0]["result"]="8"
    assert not verify("linear_equation",[3,2,11],r)
    assert solve("kinetic_energy",[2,"3/2"])["answer"]=="9/4 J"
    with pytest.raises(ValueError):
        solve("mean",["__import__('os')",1])

def test_mastery_separates_modes_and_requires_complete_pairs():
    rows=suite()["audit"]
    raw={r["id"]:solve_text(r["prompt"])["answer"] for r in rows}
    report=compare_mastery(raw,raw,mode="symbolic_reference")
    assert report["internal_target_passed"]
    assert not report["external_gate_passed"] and not report["automatic_promotion"]
    with pytest.raises(ValueError):
        compare_mastery({},raw)
    after={**raw,**{r["id"]:"" for r in rows if r["domain"]=="mean"}}
    assert not compare_mastery(raw,after,mode="symbolic_reference")["internal_target_passed"]

def test_real_peft_mechanics(selection,tmp_path):
    torch=pytest.importorskip("torch")
    pytest.importorskip("peft")
    from transformers import LlamaConfig,LlamaForCausalLM
    from super_professeur.logos_omega_neural import train
    torch.set_num_threads(1)
    model=LlamaForCausalLM(LlamaConfig(vocab_size=32,hidden_size=16,
         intermediate_size=32,num_hidden_layers=1,num_attention_heads=2,
         num_key_value_heads=2,max_position_embeddings=64))
    fresh=copy.deepcopy(model)
    plan=config(selection,Tokenizer())
    student=SimpleNamespace(model=model,tokenizer=Tokenizer(),name=plan["model"],revision=plan["revision"])
    with pytest.raises(ValueError):
        train(student,selection,plan,tmp_path/"not-authorized")
    r=train(student,selection,plan,tmp_path/"random-model-smoke",confirm_training=True)
    assert r["optimizer_steps"]==9
    assert r["base_unchanged"] and not r["evaluation_performed"]
    assert r["adapter_before_sha256"]!=r["adapter_after_sha256"]
    assert (tmp_path/"random-model-smoke"/"adapter"/"adapter_model.safetensors").exists()

    from super_professeur.logos_omega_peft_restore import restore
    root=tmp_path/"random-model-smoke"
    sha=hashlib.sha256((root/"training.json").read_bytes()).hexdigest()
    restored=SimpleNamespace(model=fresh,name=plan["model"],revision=plan["revision"])
    result=restore(restored,root,report_sha256=sha)
    assert result["restored"] and result["inference_only"]
    inputs=torch.tensor([[1,3,4,5]])
    with torch.inference_mode():
        assert torch.equal(student.model(inputs).logits,restored.model(inputs).logits)
    with pytest.raises(ValueError,match="digest"):
        restore(restored,root,report_sha256="0"*64)

def test_adaptive_observations_are_not_missing_answers():
    rows=suite()["development"]
    good=next(r for r in rows if r["domain"]=="mean" and r["language"]=="fr")
    bad=next(r for r in rows if r["domain"]=="linear_equation" and r["language"]=="fr")
    d=diagnosis({good["id"]:good["expected"],bad["id"]:""})["cells"]
    assert d["mean:fr"]["observed_accuracy"]==1
    assert d["linear_equation:fr"]["observed_accuracy"]==0
    assert d["mean:en"]["observed_accuracy"] is None
    assert d["mean:fr"]["learning_priority"]<d["mean:en"]["learning_priority"]<d["linear_equation:fr"]["learning_priority"]

def test_pinned_file_rejects_tampering(tmp_path):
    from super_professeur.logos_omega_peft_restore import read_pinned
    p=tmp_path/"data"
    p.write_bytes(b"original")
    sha=hashlib.sha256(p.read_bytes()).hexdigest()
    assert read_pinned(p,sha,1024)==b"original"
    p.write_bytes(b"changed")
    with pytest.raises(ValueError,match="digest"):
        read_pinned(p,sha,1024)
