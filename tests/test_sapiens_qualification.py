import pytest
from super_professeur.sapiens_independent import DOMAINS, digest, BUDGET
from super_professeur.sapiens_qualification import prepare, verify_manifest, REVIEW_FIELDS
from super_professeur.sapiens_cpu import MODELS
from super_professeur.config import Settings

def data():
    prompts = [{"id": f"{d}-{i}", "domain": d, "prompt": f"Question {d} {i}"}
               for d in DOMAINS for i in range(5)]
    key = {p["id"]: {"kind": "rational", "expected": "2", "critical": i < 3}
           for i, p in enumerate(prompts)}
    def report(model, rev, failures):
        return {"model_identity": model+"@"+rev*40, "prompts_sha256": digest(prompts),
                "key_sha256": digest(key), "budget": BUDGET,
                "records": [{"id": p["id"], "output": "3" if i in failures else "2", "completed": True}
                            for i, p in enumerate(prompts)]}
    b, c = report(MODELS[0], "a", {4, 9}), report(MODELS[1], "b", set())
    review = {"reviewer": "test fixture", "candidate_report_sha256": digest(c),
              "baseline_report_sha256": digest(b), "prompts_sha256": digest(prompts),
              "key_sha256": digest(key), **{f: True for f in REVIEW_FIELDS}}
    return prompts, key, digest(key), b, c, review

def test_prepare_and_verify_only():
    m = prepare(*data())
    assert verify_manifest(m, digest(m)) == (MODELS[1], "b"*40)
    assert not m["automatic_promotion"]

@pytest.mark.parametrize("kind", ["review", "regression", "critical", "no_gain", "identity", "binding"])
def test_fail_closed(kind):
    p,k,h,b,c,r = data()
    if kind == "review":
        r["pedagogy_reviewed"] = False
    elif kind == "regression":
        c["records"][8]["output"] = "3"
    elif kind == "critical":
        c["records"][0]["output"] = "3"
    elif kind == "no_gain":
        for i in (4,9): c["records"][i]["output"] = "3"
    elif kind == "identity":
        c["model_identity"] = b["model_identity"]
    else:
        r["key_sha256"] = "0"*64
    r["candidate_report_sha256"] = digest(c)
    with pytest.raises(ValueError):
        prepare(p,k,h,b,c,r)

def test_tampered_manifest():
    m = prepare(*data())
    h = digest(m)
    m["candidate"] = m["rollback"]
    with pytest.raises(ValueError):
        verify_manifest(m, h)

def test_settings_require_pair_and_exclusive_mode():
    with pytest.raises(ValueError):
        Settings(qualified_manifest="x")
    with pytest.raises(ValueError):
        Settings(qualified_manifest="x", qualified_manifest_sha256="a"*64, local_model="test")

def test_default_provider_unchanged():
    assert Settings().qualified_manifest is None
