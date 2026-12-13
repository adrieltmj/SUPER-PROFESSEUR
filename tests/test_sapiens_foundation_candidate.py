from copy import deepcopy
import pytest
from super_professeur.sapiens_foundation_candidate import candidate,validate,MODEL_ID,REVISION
from super_professeur.genesis_certificates import checksum

def test_immutable_candidate_not_training_authorization():
    spec=candidate();r=validate(spec)
    assert spec["model"]["id"]==MODEL_ID=="Qwen/Qwen3-4B-Instruct-2507"
    assert len(REVISION)==40
    assert spec["model"]["revision"]==spec["model"]["tokenizer_revision"]==REVISION
    assert spec["resource_estimate"]["bf16_weight_bytes_approx"]==8_000_000_000
    assert spec["loading"]["use_safetensors"] and not spec["loading"]["trust_remote_code"]
    assert not spec["readiness"]["weights_downloaded"]
    assert not r["ready_to_train"] and not r["execution_authorized"]
    assert not spec["technical_pilot_ready"] and not spec["automatic_promotion"]
    assert r["configuration_sha256"]==checksum(spec)
    assert validate(candidate())==r

@pytest.mark.parametrize("change",["floating_revision","tokenizer_change","unsafe_loader","unbounded_context","promote","paid","objective"])
def test_reject_unreviewed_configuration(change):
    s=candidate()
    if change=="floating_revision":s["model"]["revision"]="main"
    elif change=="tokenizer_change":s["model"]["tokenizer_revision"]="main"
    elif change=="unsafe_loader":s["loading"]["trust_remote_code"]=True
    elif change=="unbounded_context":s["pilot"]["max_sequence_tokens"]=262144
    elif change=="promote":s["automatic_promotion"]=True
    elif change=="paid":s["readiness"]["paid_compute_authorized"]=True
    else:s["pilot"]["objective"]="historical_AB_contrastive"
    with pytest.raises(ValueError,match="pinned specification"):validate(s)

def test_safe_exact_download_allowlist():
    files=candidate()["loading"]["allow_patterns"]
    assert len(files)==len(set(files))==12
    assert sum(x.endswith(".safetensors") for x in files)==3
    assert all("/" not in x and "*" not in x and not x.endswith((".bin",".pth",".pt",".py")) for x in files)
