import hashlib
import json
import pytest
from super_professeur.logos_omega_gpu_exam import adapter_manifest,evaluate,MODEL

def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()

@pytest.fixture
def adapter(tmp_path):
    p=tmp_path/"adapter";p.mkdir()
    (p/"adapter_config.json").write_text(json.dumps({"base_model_name_or_path":MODEL,
        "peft_type":"LORA","r":8,"target_modules":["q_proj","v_proj"]}))
    (p/"adapter_model.safetensors").write_bytes(b"synthetic test fixture")
    m={f.name:sha(f) for f in p.iterdir()}
    (p/"manifest.json").write_text(json.dumps(m))
    return p,sha(p/"manifest.json"),m

def test_manifest_is_pinned_and_tampering_rejected(adapter):
    p,h,m=adapter
    assert adapter_manifest(p,h)==m
    with pytest.raises(ValueError,match="commitment"):
        adapter_manifest(p,"0"*64)
    (p/"adapter_model.safetensors").write_bytes(b"modified")
    with pytest.raises(ValueError,match="hash mismatch"):
        adapter_manifest(p,h)

def test_manifest_rejects_unexpected_path(adapter):
    p,h,m=adapter
    m["../other"]="0"*64
    (p/"manifest.json").write_text(json.dumps(m))
    with pytest.raises(ValueError,match="Unexpected adapter files"):
        adapter_manifest(p,sha(p/"manifest.json"))

def test_eval_requires_permission_before_gpu_or_file_access(tmp_path):
    with pytest.raises(ValueError,match="authorization"):
        evaluate(tmp_path/"missing","0"*64,tmp_path/"missing_adapter","0"*64,
                 "0"*64,tmp_path/"output")
    assert not (tmp_path/"output").exists()


def test_gpu_rejects_private_metadata_before_adapter_or_cuda(tmp_path):
    rows=[{"id":format(i,"064x"),"prompt":"Question "+str(i),"parameters":[1,2]} for i in range(1200)]
    p=tmp_path/"private.json"
    p.write_text(json.dumps(rows))
    with pytest.raises(ValueError,match="question-only"):
        evaluate(p,sha(p),tmp_path/"missing_adapter","0"*64,"0"*64,tmp_path/"output",confirm=True)
    assert not (tmp_path/"output").exists()


def test_range_bounds():
    from super_professeur.logos_omega_gpu_exam import select_range
    rows=list(range(10))
    assert select_range(rows,2,3)==[2,3,4]
    assert select_range(rows,8)==[8,9]
    for offset,count in ((-1,2),(10,1),(9,2),(0,0),(True,1),(0,True)):
        with pytest.raises(ValueError):select_range(rows,offset,count)

def test_merge_complete_shards_only(tmp_path):
    from super_professeur.logos_omega_gpu_exam import merge_shards,BASE_SHA
    from super_professeur.logos_v3_provider import MANIFEST_SHA,ADAPTER_SHA
    from super_professeur.logos_omega_foundation import digest
    rows=[{"id":format(i,"064x"),"prompt":"Synthetic question "+str(i)} for i in range(1200)]
    q=tmp_path/"questions.json";q.write_text(json.dumps(rows))
    expected={"question_file_sha256":sha(q),"inference_questions_digest":digest(rows),
              "base_parameter_sha256":BASE_SHA,"adapter_manifest_sha256":MANIFEST_SHA,
              "adapter_parameter_sha256":ADAPTER_SHA,"mode":"neural_only","total_cases":len(rows),
              "training_performed":False,"answer_key_loaded":False,"external_validation":False,
              "automatic_promotion":False}
    def part(name,start,end):
        p=tmp_path/name;p.mkdir()
        for file in ("base.json","candidate.json"):
            (p/file).write_text(json.dumps({r["id"]:"fixture" for r in rows[start:end]}))
        report={**expected,"offset":start,"end":end,"cases":end-start,
                "base_predictions_sha256":sha(p/"base.json"),
                "candidate_predictions_sha256":sha(p/"candidate.json")}
        rp=p/"report.json";rp.write_text(json.dumps(report))
        return rp,sha(rp)
    a=part("first",0,600);b=part("second",600,1200)
    root=tmp_path/"merged"
    report=merge_shards(q,sha(q),[b,a],root)
    assert report["cases"]==1200 and not report["external_validation"]
    assert len(json.loads((root/"base.json").read_text()))==1200
    assert report["base_predictions_sha256"]==sha(root/"base.json")
    for parts in ([a],[a,a],[a,part("overlap",599,1200)]):
        with pytest.raises(ValueError,match="coverage|overlap"):
            merge_shards(q,sha(q),parts,tmp_path/"invalid")
    assert not (tmp_path/"invalid").exists()
    (b[0].parent/"candidate.json").write_text("{}")
    with pytest.raises(ValueError,match="commitment"):
        merge_shards(q,sha(q),[a,b],tmp_path/"tampered")
