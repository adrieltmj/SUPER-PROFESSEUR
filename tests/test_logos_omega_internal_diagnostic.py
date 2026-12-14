import json
import hashlib
import pytest
from super_professeur.logos_omega_internal_diagnostic import diagnostic_rows,transport,prepare,score,validate_transport
from super_professeur.logos_omega_data import dataset,protected_keys,problem_key,recompute
from super_professeur.logos_omega_examiner import validate_inference_questions

def test_internal_diagnostic_is_balanced_and_excluded(tmp_path):
    rows=diagnostic_rows()
    assert rows==diagnostic_rows() and len(rows)==120
    keys={problem_key(r["domain"],r["parameters"]) for r in rows}
    assert len(keys)==120
    assert not keys & (protected_keys()|{r["canonical_problem_id"] for r in dataset()})
    assert all(sum(r["domain"]==d and r["language"]==l for r in rows)==10
               for d,l in {(r["domain"],r["language"]) for r in rows})
    root=tmp_path/"diagnostic"
    m=prepare(root)
    raw=(root/"inference.json").read_bytes()
    assert m["question_file_sha256"]==hashlib.sha256(raw).hexdigest()
    assert validate_transport(json.loads(raw))["cases"]==120
    with pytest.raises(ValueError):validate_inference_questions(json.loads(raw))
    with pytest.raises(ValueError):validate_transport(transport(rows)[::-1])
    expected={r["id"]:recompute({"topic":r["domain"],"parameters":r["parameters"]}) for r in rows}
    report=score(expected,expected)
    assert report["after"]==120 and report["retention"]==1
    assert not report["external_gate_passed"]
    with pytest.raises(ValueError):score({},expected)
