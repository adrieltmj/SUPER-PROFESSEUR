import copy
import pytest
from super_professeur.sapiens_v5_authorized_training import (
    validate_report,verify_runtime,load_approved,ADAPTER_SHA,TOKENIZER,TRAINING_SHA,SUITES,SOURCE_SHA)

def fixture():
    return {"source_archive_sha256":SOURCE_SHA,"adapter_sha256":ADAPTER_SHA,
       "source_hashes":{"v3_final":ADAPTER_SHA},"tokenizer":dict(TOKENIZER),
       "training_performed":False,"restore_verified":True,"forward_loss":0.01,
       "software":{"training_sha256":TRAINING_SHA,"evaluation_commitments":dict(SUITES),
                   "training_examples":736,"exact_prompt_overlap":0},
       "perturbation_restore":{"before_sha256":ADAPTER_SHA,"restored_sha256":ADAPTER_SHA,"perturbed_sha256":"b"*64}}

def test_runtime_gate():
    r=fixture()
    assert verify_runtime(r,copy.deepcopy(r))
    changed=copy.deepcopy(r);changed["source_hashes"]["baseline_v2"]="c"*64
    with pytest.raises(ValueError):verify_runtime(r,changed)
    changed=copy.deepcopy(r);changed["tokenizer"]["max_tokens"]=392
    with pytest.raises(ValueError):verify_runtime(r,changed)
    changed=copy.deepcopy(r);changed["perturbation_restore"]["perturbed_sha256"]=ADAPTER_SHA
    with pytest.raises(ValueError):validate_report(changed)
    changed=copy.deepcopy(r);changed["forward_loss"]=float("nan")
    with pytest.raises(ValueError):validate_report(changed)

def test_bad_archive(tmp_path):
    p=tmp_path/"bad.zip";p.write_bytes(b"not authorized")
    with pytest.raises(ValueError):load_approved(p)
