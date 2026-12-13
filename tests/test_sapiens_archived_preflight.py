"""Keep real qualification records reproducible; no download or training."""
import json
from pathlib import Path
from super_professeur.genesis_certificates import checksum
from super_professeur.sapiens_model_acquisition import validate_manifest
from super_professeur.sapiens_scientific_curriculum import generate,validate

ROOT=Path(__file__).resolve().parent.parent/"benchmarks"

def load(name):return json.loads((ROOT/name).read_text(encoding="utf-8"))

def test_archived_publisher_manifest():
    m=load("publisher_manifest_49121648977.json")
    assert m["sha256"]=="a7e64ee82a1b166d22d280ee7f458fed0fee9f7d3802372de2e67b08fdd50874"
    assert validate_manifest(m,m["sha256"])==8060915998

def test_archived_tokenizer_corpus_and_publisher_consistency():
    t=load("tokenizer_preflight_49121285989.json")
    m=load("publisher_manifest_49121648977.json")
    assert t["sha256"]==checksum({k:v for k,v in t.items() if k!="sha256"})
    assert t["model"]==m["model"] and t["revision"]==m["revision"]
    assert t["corpus_manifest_sha256"]==validate(generate())["sha256"]
    for name,r in t["publisher_files"].items():
        assert r["bytes"]==m["files"][name]["bytes"]
        if m["files"][name]["algorithm"]=="sha256":
            assert r["sha256"]==m["files"][name]["digest"]
    assert t["tokenizer_preflight_passed"] and not t["training_performed"]
    assert not t["technical_pilot_ready"] and not t["training_rights_approved"]
