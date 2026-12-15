import pytest
from super_professeur.sapiens_curriculum import generate
from super_professeur.sapiens_training import MODEL, REVISION, CORPUS, score
from super_professeur.sapiens_pilot_diagnostic import diagnose


def report(rows, n):
    records = []
    for i, row in enumerate(rows):
        output = row["chosen"] if i < n else row["rejected"]
        records.append({"id": row["id"], "family": row["family"],
                        "language": row["language"], "completed": True,
                        "output": output, **score(output, row)})
    return {"records": records, "total": len(rows), "completed": len(rows),
            **{k: sum(r[k] for r in records)
               for k in ("correct", "candidate", "exact_expression")},
            "candidates": sum(r["candidate"] for r in records),
            "exact_expressions": sum(r["exact_expression"] for r in records)}


def fixture():
    rows = generate()
    return {"model": MODEL, "revision": REVISION, "corpus_sha256": CORPUS,
            "before": {k: report(rows[k], 0) for k in ("validation", "transfer")},
            "after": {k: report(rows[k], 40) for k in ("validation", "transfer")}}


def test_diagnostic_counts():
    result = diagnose(fixture())
    assert result["groups"]["validation"]["all"]["after"] == {
        "correct": 40, "wrong_candidate": 8}
    assert result["groups"]["transfer"]["all"]["gains"] == 40
    assert result["fresh_qualification_required"] and not result["release_permitted"]
    assert not result["evaluation_targets_exported"]


@pytest.mark.parametrize("kind", ["identity", "score", "raw"])
def test_rejects_tampering(kind):
    data = fixture()
    if kind == "identity":
        data["revision"] = "wrong"
    elif kind == "score":
        data["after"]["validation"]["correct"] = 48
    else:
        data["before"]["transfer"]["records"][0]["output"] = "invalid"
    with pytest.raises(ValueError):
        diagnose(data)
