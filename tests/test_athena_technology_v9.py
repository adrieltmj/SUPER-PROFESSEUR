from copy import deepcopy
from collections import Counter
from fractions import Fraction
import hashlib
import json
import pytest
from tools import athena_technology_corpus as v8
from tools import athena_technology_audit as checks
from tools import athena_technology_reasoning as v9


def test_v8_audit():
    a=checks.audit()
    assert (a["rows"],a["locally_checked_rows"],a["checks"],a["errors"])==(108,38,59,0)
    assert a["pending_full_reference_review"]==108 and a["no_numeric_oracle_rows"]==70
    assert not a["independent_reviewed"] and not a["training_authorized"]
    assert len({r["id"] for r in a["records"]})==108
    assert all(c["passed"] for r in a["records"] for c in r["checks"])


def test_numerical_audit_fails_closed(monkeypatch):
    original=checks.reference_checks
    def broken():
        all_checks=original()
        all_checks["file-size-units"]=[("octets",13312,13,"13 312 octets")]
        return all_checks
    monkeypatch.setattr(checks,"reference_checks",broken)
    with pytest.raises(ValueError,match="reference checks failed"):
        checks.audit()


def test_all_existing_rows_unchanged_and_new_train_only():
    old=v8.generate()
    rows=v9.generate()
    assert rows["train"][:72]==old["train"]
    assert rows["validation"]==old["validation"]
    new=rows["train"][72:]
    assert len(new)==36 and len({r["family"] for r in new})==18
    assert all(n==2 for n in Counter(r["target"] for r in new).values())
    assert set(Counter(r["target"] for r in new))=={t for t in v8.targets() if t[-1] in "456"}
    assert len({r["id"] for r in new})==36 and len({r["prompt_exact_sha256"] for r in new})==36
    assert all(r["split"]=="train" for r in new)
    known={r["prompt_fingerprint_sha256"] for split in old.values() for r in split}|set(v8.previous_fingerprints())
    assert not known & {r["prompt_fingerprint_sha256"] for r in new}


@pytest.mark.parametrize("case",v9.CASES,ids=[r[1] for r in v9.CASES])
def test_each_case_both_references(case):
    target,family,template,labels,method,variants=case
    examples=[r for r in v9.generate()["train"] if r["family"]==family]
    assert len(examples)==2
    for row,(args,reference) in zip(examples,variants):
        values=tuple(Fraction(x["value"]) for x in row["expected"])
        assert values==tuple(map(Fraction,reference))
        assert tuple(map(Fraction,v9.ORACLES[family](*args)))==values
        assert [q["quantity"] for q in row["expected"]]==list(labels)
        assert row["id"]==v8.digest({k:v for k,v in row.items() if k!="id"})
        assert row["local_arithmetic_checked"] and not row["origin"]["independent_reviewed"]
        for field in row["expected"]:
            assert f'{field["quantity"]} = {field["value"]}' in row["messages"][-1]["content"]


def test_bad_oracle_fails_closed(monkeypatch):
    monkeypatch.setitem(v9.ORACLES,"test-runner-scheduling",lambda *args:(0,0,0))
    with pytest.raises(ValueError,match="arithmetic discrepancy"):
        v9.generate()


def test_manifest_integrity_and_validation_hash():
    rows=v9.generate()
    report=v9.manifest(rows)
    assert report["splits"]["train"]["rows"]==108 and report["splits"]["validation"]["rows"]==36
    assert report["splits"]["validation"]["sha256"]==v8.manifest(v8.generate())["splits"]["validation"]["sha256"]
    assert not report["training_authorized"] and report["final_holdout"]=="external_not_supplied"
    broken=deepcopy(rows)
    broken["train"][-1]["messages"][-1]["content"]+=" modified"
    with pytest.raises(ValueError):
        v9.manifest(broken)


@pytest.mark.parametrize("split",["train","validation"])
def test_exports_are_isolated(tmp_path,split):
    target=tmp_path/"pack"
    report=v9.export(target,split)
    assert {f.name for f in target.iterdir()}=={split+".jsonl","manifest.json"}
    raw=(target/(split+".jsonl")).read_bytes()
    assert hashlib.sha256(raw).hexdigest()==report["sha256"]
    assert all(json.loads(line)["split"]==split for line in raw.splitlines())
    with pytest.raises(FileExistsError):
        v9.export(target,split)


def commits():
    return [{"target":t,"family":f"external-q-{i}",
             "prompt_fingerprint_sha256":hashlib.sha256(f"dummy-v9-{i}".encode()).hexdigest()}
            for i,t in enumerate(sorted(v8.targets()))]


@pytest.mark.parametrize("key",["family","prompt_fingerprint_sha256"])
def test_holdout_new_collision_rejected(key):
    c=commits()
    assert v9.audit_holdout_commitments(c)["normalized_disjoint"]
    c[0][key]=v9.generate()["train"][-1][key]
    with pytest.raises(ValueError,match="V9"):
        v9.audit_holdout_commitments(c)
