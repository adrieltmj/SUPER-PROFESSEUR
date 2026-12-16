import math
import struct
import json
import hashlib
import pytest
from pathlib import Path
from super_professeur.sapiens_v6_runner import allocate_arm_seconds,BudgetExceeded
from super_professeur.sapiens_v6_r1_result import raw_digest
from super_professeur.sapiens_v6_error_audit import tensor_fingerprints

def test_balanced_runtime_reserves_export():
    assert allocate_arm_seconds(1700,54.21)==835
    assert allocate_arm_seconds(1250,54.21)==610
    assert allocate_arm_seconds(3000,54.21)==840
    for bad in (100,250):
        with pytest.raises(BudgetExceeded):allocate_arm_seconds(bad,54.21)
    with pytest.raises(ValueError):allocate_arm_seconds(float("nan"),54.21)

def test_raw_checkpoint_hash(tmp_path):
    path=tmp_path/"t.safetensors"
    header=json.dumps({"x":{"dtype":"F32","shape":[2],"data_offsets":[0,8]}}).encode()
    data=struct.pack("<ff",1.,2.)
    path.write_bytes(struct.pack("<Q",len(header))+header+data)
    ref=tensor_fingerprints(path.read_bytes())
    assert raw_digest(path,ref)==hashlib.sha256(b"x\0(2,)\0"+data).hexdigest()
    path.write_bytes(struct.pack("<Q",len(header))+header+struct.pack("<ff",math.nan,2.))
    with pytest.raises(ValueError):raw_digest(path,ref)

def test_workflow_draft_guard():
    p=Path(__file__).resolve().parents[1]/".github/workflows/sapiens-v6-r1-training.yml"
    w=p.read_text()
    assert "github.run_attempt == 1" in w and "timeout-minutes: 30" in w
    assert "training/v6-r1-cpu-authorized" in w and "TRAINING_ENABLED is True" in w
    assert "workflow_dispatch:" not in w and "schedule:" not in w
    assert "contents: read" in w and "r1-diagnostic.zip" in w and "sapiens_v6_r1_result" in w
