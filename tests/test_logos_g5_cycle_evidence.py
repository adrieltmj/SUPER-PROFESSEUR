import hashlib
import json
import pytest
from super_professeur import logos_g5_cycle_evidence as e
from super_professeur.logos_omega_foundation import digest
from super_professeur.logos_omega_data import recompute

def write(path,obj):
    path.write_text(json.dumps(obj))
    return hashlib.sha256(path.read_bytes()).hexdigest()

@pytest.fixture(scope="module")
def planned():
    return e.plan()["cycles"]

@pytest.fixture
def evidence(tmp_path,monkeypatch,planned):
    import super_professeur.logos_omega_internal_diagnostic as diag
    rows=diag.diagnostic_rows()
    monkeypatch.setattr(diag,"diagnostic_rows",lambda:rows)
    monkeypatch.setattr(e,"diagnostic_rows",lambda:rows)
    monkeypatch.setattr(e,"plan",lambda:{"cycles":planned})
    expected={r["id"]:recompute({"topic":r["domain"],"parameters":r["parameters"]}) for r in rows}
    def predictions(correct):
        return {i:v if j in correct else "" for j,(i,v) in enumerate(expected.items())}
    base=predictions(set(range(26)))
    v3=predictions(set(range(2,40)))
    monkeypatch.setattr(e,"load_verified_result",lambda *a:(base,v3))
    monkeypatch.setattr(e,"verify_checkpoint",lambda *a:{"fixture":True})
    transport=e.transport(rows)
    qsha=hashlib.sha256(json.dumps(transport,sort_keys=True,ensure_ascii=False,separators=(",",":")).encode()).hexdigest()
    def bundle(cycle,parent_sha,parent_manifest,previous_training,correct):
        root=tmp_path/str(cycle)
        root.mkdir();(root/"evaluation").mkdir()
        candidate_sha=str(cycle)*64
        manifest_sha=str(cycle+2)*64
        c=planned[cycle-1]
        tr={"protocol":e.PROTOCOL,"cycle":cycle,"steps":108,"curriculum_sha256":c["curriculum_sha256"],
            "ordered_manifest_sha256":c["ordered_manifest_sha256"],"parent_adapter_sha256":parent_sha,
            "parent_manifest_sha256":parent_manifest,"parent_training_sha256":previous_training,
            "base_before":e.BASE_SHA,"base_after":e.BASE_SHA,"trainable_parameters":e.PARAMETERS,
            "checkpoint":"adapter-step-108","training_performed":True,"restored_identity_verified":True,
            "automatic_promotion":False,"adapter_after":candidate_sha,"manifest_sha256":manifest_sha,
            "preflight_sha256":"f"*64}
        training_sha=write(root/"training.json",tr)
        bsha=write(root/"evaluation/base.json",base)
        asha=write(root/"evaluation/candidate.json",predictions(correct))
        rep={"mode":e.MODE,"cases":120,"total_cases":120,"offset":0,"end":120,
             "question_file_sha256":qsha,"inference_questions_digest":digest(transport),
             "base_parameter_sha256":e.BASE_SHA,"adapter_manifest_sha256":manifest_sha,
             "adapter_parameter_sha256":candidate_sha,"base_predictions_sha256":bsha,
             "candidate_predictions_sha256":asha,"training_performed":False,"answer_key_loaded":False,
             "external_validation":False,"automatic_promotion":False}
        eval_sha=write(root/"evaluation/report.json",rep)
        return {"root":root,"training_sha256":training_sha,"evaluation_sha256":eval_sha}
    return bundle

def test_successful_chain_is_not_qualification(evidence):
    a=evidence(1,e.ADAPTER_SHA,e.MANIFEST_SHA,None,set(range(41)))
    b=evidence(2,"1"*64,"3"*64,a["training_sha256"],set(range(42)))
    r=e.review_chain(None,[a,b])
    assert r["two_cycle_evidence_complete"] and r["internal_metrics_pass"]
    assert not r["g5_accepted"] and not r["training_authorized"] and not r["gpu_spending_authorized"]

def test_stagnation_blocks_second_cycle(evidence):
    a=evidence(1,e.ADAPTER_SHA,e.MANIFEST_SHA,None,set(range(2,40)))
    r=e.review_chain(None,[a])
    assert not r["internal_metrics_pass"]
    with pytest.raises(ValueError,match="blocked"):
        e.review_chain(None,[a,a])

def test_parent_link_mismatch(evidence):
    a=evidence(1,e.ADAPTER_SHA,e.MANIFEST_SHA,None,set(range(41)))
    b=evidence(2,e.ADAPTER_SHA,"3"*64,a["training_sha256"],set(range(42)))
    with pytest.raises(ValueError,match="parent chain"):
        e.review_chain(None,[a,b])

def test_tampered_raw_predictions(evidence):
    a=evidence(1,e.ADAPTER_SHA,e.MANIFEST_SHA,None,set(range(41)))
    (a["root"]/"evaluation/candidate.json").write_text("{}")
    with pytest.raises(ValueError,match="commitment"):
        e.review_chain(None,[a])

def test_changed_base_predictions_are_rejected_even_if_rehashed(evidence):
    a=evidence(1,e.ADAPTER_SHA,e.MANIFEST_SHA,None,set(range(41)))
    root=a["root"]/"evaluation"
    report=json.loads((root/"report.json").read_text())
    report["base_predictions_sha256"]=write(root/"base.json",{})
    a["evaluation_sha256"]=write(root/"report.json",report)
    with pytest.raises(ValueError,match="not reproduced"):
        e.review_chain(None,[a])

def test_manifest_inventory_and_tensor_identity(tmp_path,monkeypatch):
    files={"adapter_config.json":"fixture","adapter_model.safetensors":"fixture"}
    for name in list(files)+["manifest.json"]:
        (tmp_path/name).write_bytes(b"fixture")
    monkeypatch.setattr(e,"adapter_manifest",lambda *a:files)
    monkeypatch.setattr(e,"tensor_digest",lambda *a:{"tensors":112,"parameters":2523136,"serialized_parameter_sha256":"a"*64})
    assert e.verify_checkpoint(tmp_path,"b"*64,"a"*64)["parameters"]==2523136
    with pytest.raises(ValueError,match="tensor commitment"):
        e.verify_checkpoint(tmp_path,"b"*64,"c"*64)
    (tmp_path/"unexpected").write_text("x")
    with pytest.raises(ValueError,match="Unexpected checkpoint"):
        e.verify_checkpoint(tmp_path,"b"*64,"a"*64)
