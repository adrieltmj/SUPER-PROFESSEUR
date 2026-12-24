import hashlib
import json
from collections import Counter
from copy import deepcopy
from fractions import Fraction as F
from math import isqrt
from statistics import median
import pytest

from tools import athena_technology_corpus as corpus
from tools.athena_technology_corpus_data import EXAMPLES


def rows_by_family():
    return {r["family"]: r for split in corpus.generate().values() for r in split}


def test_all_targets_balanced_and_disjoint():
    rows = corpus.generate()
    assert len(rows["train"]) == 72 and len(rows["validation"]) == 36
    assert set(rows) == {"train", "validation"}
    assert Counter(r["target"] for r in rows["train"]) == dict.fromkeys(corpus.targets(), 2)
    assert Counter(r["target"] for r in rows["validation"]) == dict.fromkeys(corpus.targets(), 1)
    for key in ("id", "family", "prompt_fingerprint_sha256"):
        a, b = ({r[key] for r in rows[x]} for x in corpus.SPLITS)
        assert len(a) == 72 and len(b) == 36 and not a & b
    assert not {r["prompt_fingerprint_sha256"] for v in rows.values() for r in v} & corpus.previous_fingerprints()


def test_record_provenance_and_integrity():
    for r in rows_by_family().values():
        assert r["origin"]["curriculum_target"] == r["target"]
        assert r["origin"]["curriculum_ref"] == corpus.SOURCE_REF
        assert r["origin"]["type"] == "original_synthetic"
        assert not r["origin"]["independent_reviewed"]
        assert [m["role"] for m in r["messages"]] == ["system", "user", "assistant"]
        assert r["language"] == "fr"
        assert r["id"] == corpus.digest({k:v for k,v in r.items() if k != "id"})


def test_numeric_reference_examples():
    # Separate reference arithmetic for a selection of authored numeric cases.
    refs = {
        "file-size-units": (13*1024, "13 312 octets"),
        "binary-search-bound": ((32).bit_length(), "6 comparaisons"),
        "graph-bfs": (2, "2 arêtes"),
        "scaling-baseline": (168//42, "4 = 2²"),
        "class-imbalance": (F(97,100), "97 %"),
        "linear-prediction": (12-(2*4+1), "12 − 9 = 3"),
        "macro-micro": ((F(90,100)+F(5,10))/2, "70 %"),
        "calibration-reference": (F(12,20)-F(80,100), "−20 points"),
        "paired-model-errors": (F(32-30,40), "5 points"),
        "lever-model": (F(12*10,30), "4 N"),
        "sensor-calibration": (11-10, "1 cm"),
        "measurement-noise": (F(sum([14,16,15,15]),4), "15 unités"),
        "planar-link-distance": (isqrt(3**2+4**2), "5 cm"),
        "repeatability-variance": (F(sum([6,7,11]),3), "8 s"),
        "series-current": (F(6,4+8), "0,5 A"),
        "parallel-resistance": (1/(F(1,6)+F(1,3)), "2 Ω"),
        "rc-time-scale": (F(2000*10,10**6), "20 ms"),
        "digital-noise-margin": (F(8,10)-F(3,10), "0,5 V"),
        "symbol-duration": (F(3)/F(1,4), "12 symboles"),
        "frequency-period": (F(40,2), "20 Hz"),
        "symbol-versus-bit": (120*2, "240 bits/s"),
        "moving-average": (F(2+8+5,3), "5"),
        "quantization-error": (F(2,10)/2, "0,1 V"),
        "transmission-delay": (F(8000,2_000_000)*1000, "4 ms"),
        "measurement-aggregation": (median([10,12,50]), "12 ms"),
        "log-completeness": (F(80,100), "80 %"),
        "defensive-classifier-eval": (F(20-4,20), "80 %"),
    }
    expected = [13312,6,2,4,F(97,100),3,F(7,10),F(-1,5),F(1,20),
                4,1,15,5,8,F(1,2),2,F(1,50),F(1,2),12,20,240,5,
                F(1,10),4,12,F(4,5),F(4,5)]
    assert [v[0] for v in refs.values()] == expected
    rows = rows_by_family()
    for family, (_, phrase) in refs.items():
        assert phrase in rows[family]["messages"][-1]["content"]


def test_digit_and_typography_normalization():
    assert corpus.fingerprint("Ａ Exemple : 17,5 !") == corpus.fingerprint("a exemple 99")


@pytest.mark.parametrize("change", ["duplicate-family", "numeric-variant", "missing-target", "bad-split", "bad-question"])
def test_reject_bad_candidate(change):
    rows = list(EXAMPLES)
    t,s,f,q,a = rows[0]
    if change == "duplicate-family":
        rows[0] = (t,s,rows[1][2],q,a)
    elif change == "numeric-variant":
        rows[1] = (*rows[1][:3],q.replace("7 Kio","8 Kio"),a)
    elif change == "missing-target":
        rows.pop()
    elif change == "bad-split":
        rows[0] = (t,"holdout",f,q,a)
    else:
        rows[0] = (t,s,f,None,a)
    with pytest.raises(ValueError):
        corpus.generate(rows)


def test_reject_legacy_prompt():
    row = list(EXAMPLES[0])
    row[3] = corpus.tutor.TRANSFER[row[0]][0]
    with pytest.raises(ValueError):
        corpus.generate([tuple(row), *EXAMPLES[1:]])


def test_manifest_detects_tampering():
    a = corpus.generate()
    b = corpus.generate()
    assert a == b
    m = corpus.manifest(a)
    assert m["final_holdout"] == "external_not_supplied"
    assert not m["training_authorized"] and not m["semantic_contamination_checked"]
    a["train"][0]["messages"][-1]["content"] += " altéré"
    with pytest.raises(ValueError):
        corpus.manifest(a)


def test_split_exports_no_overwrite(tmp_path):
    for split, expected in (("train",72),("validation",36)):
        folder = tmp_path/split
        meta = corpus.export(folder,split)
        assert {f.name for f in folder.iterdir()} == {"manifest.json",split+".jsonl"}
        data = (folder/(split+".jsonl")).read_bytes()
        assert hashlib.sha256(data).hexdigest() == meta["sha256"]
        rows = [json.loads(line) for line in data.splitlines()]
        assert len(rows) == expected and {r["split"] for r in rows} == {split}
        with pytest.raises(FileExistsError):
            corpus.export(folder,split)
    with pytest.raises(ValueError):
        corpus.export(tmp_path/"holdout","holdout")


def fake_commitments():
    return [{"target": t, "family": f"external-test-{i}",
             "prompt_fingerprint_sha256": hashlib.sha256(f"mock-{i}".encode()).hexdigest()}
            for i,t in enumerate(sorted(corpus.targets()))]


def test_external_commitment_metadata_only():
    result = corpus.audit_holdout_commitments(fake_commitments())
    assert result["targets"] == 36 and result["normalized_disjoint"]
    assert not result["semantic_disjoint_certified"] and not result["independence_verified"]


@pytest.mark.parametrize("kind",["known-fingerprint","known-family","prior-fingerprint","duplicate","answer","missing","malformed"])
def test_reject_overlapping_or_bad_commitment(kind):
    a = fake_commitments()
    row = corpus.generate()["train"][0]
    if kind == "known-fingerprint":
        a[0]["prompt_fingerprint_sha256"] = row["prompt_fingerprint_sha256"]
    elif kind == "known-family":
        a[0]["family"] = row["family"]
    elif kind == "prior-fingerprint":
        a[0]["prompt_fingerprint_sha256"] = next(iter(corpus.previous_fingerprints()))
    elif kind == "duplicate":
        a[0]["prompt_fingerprint_sha256"] = a[1]["prompt_fingerprint_sha256"]
    elif kind == "answer":
        a[0]["answer"] = "not allowed"
    elif kind == "missing":
        a[0]["target"] = a[1]["target"]
    else:
        a[0]["prompt_fingerprint_sha256"] = "bad"
    with pytest.raises(ValueError):
        corpus.audit_holdout_commitments(a)
