"""Run offline after athena_receipt.py with the same three arguments.

Only the pinned archive's scoring and logging modules are loaded. All simulated
outputs are temporary. The two local folders test consistency, not independent
custody. No model or actual inference is involved.
"""
import argparse
import io
import json
import math
import re
from pathlib import Path
import sqlite3
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from athena_receipt import BENCH, STAGE, audit, pinned, require


def documents(stage):
    with ZipFile(io.BytesIO(pinned(stage, STAGE))) as z:
        cards = json.loads(z.read("cards.json"))
        entries = [json.loads(line) for line in z.read("quarantine.jsonl").splitlines()]
    index = {(r["group"], r["language"]): r for r in entries}
    require(len(cards) == 8 and len(index) == len(entries) == 16, "wrong count")
    checked = 0
    for card in cards:
        check = card["check"]
        for lang in ("fr", "en"):
            row = index[card["id"], lang]
            expected = [{"role": role, "content": card[lang][field]}
                        for role, field in (("user", "question"), ("assistant", "answer"))]
            require(row["messages"] == expected and row["source_url"] == card["source"]
                    and row["publisher"] == card["publisher"] and row["domain"] == card["domain"],
                    "source or translation changed")
            if not check:
                continue
            values = check["inputs"]
            kind = check["kind"]
            if kind == "uncertainty":
                a, b, cov = values
                require(cov == 0, "expected independent inputs")
                result = str(math.hypot(a, b)).removesuffix(".0")
            elif kind == "wavelength":
                result = "%.3f" % (values[0] / values[1])
                if lang == "fr":
                    result = result.replace(".", ",")
                result += " m"
            elif kind == "residual":
                result = f"{values[0] - values[1]:+d}"
            elif kind == "dimension":
                require(tuple(map(sum, zip(*values, strict=True))) == (1, 1, -2), "dimension")
                result = "kg·m·s⁻²"
            elif kind == "ratio":
                require(values[0] == 2 * values[1], "ratio")
                result = "double l'énergie" if lang == "fr" else "doubles the energy"
            else:
                raise ValueError("unexpected example")
            answer = card[lang]["answer"]
            require(re.search(r"(?<![\w.,])" + re.escape(result) + r"(?!\w|[.,]\d)", answer),
                    "missing displayed result")
            checked += 1
    require(checked == 10, "missing example")
    return checked


def simulate(root):
    # Executed in a fresh isolated interpreter; caller supplies only pinned modules.
    sys.path.insert(0, str(root))
    import baseline
    import journal
    import resume
    import paired_analysis

    rows = baseline.build()
    require(rows == json.loads((root / "suite.json").read_bytes()), "suite drift")
    db = root / "simulation.sqlite"
    anchor = root / "separate" / "receipt"
    anchor.parent.mkdir()
    identity = {"simulation_only": True}
    with resume.writer_lock(db):
        log = journal.Journal(db, identity, rows, anchor)
        try:
            for row in rows[:73]:
                log.append("base", row["id"], "INVALID", 0.0)
        finally:
            log.close()
    partial = journal.recover(db, identity, rows, anchor)
    require(not partial["complete"] and len(partial["outputs"]["base"]) == 73, "partial")
    with resume.writer_lock(db):
        log = resume.reopen(db, identity, rows, anchor)
        try:
            for phase in ("base", "adapted"):
                for row in resume.remaining(log, phase, rows):
                    fake = "INVALID" if phase == "base" else row["expected"]
                    log.append(phase, row["id"], fake, 0.0)
        finally:
            log.close()
    state = journal.recover(db, identity, rows, anchor)
    require(state["complete"] and state["anchor_verified"], "incomplete simulation")
    outputs = state["outputs"]
    summary = paired_analysis.summarize(rows, outputs["base"], outputs["adapted"], baseline.grade)
    require(summary["prompt_gains"] == len(rows) and summary["fully_correct_group_gains"] == 96
            and summary["prompt_losses"] == 0 and not summary["qualification_pass"],
            "unexpected synthetic scoring")
    with sqlite3.connect(db) as con:
        con.execute("DELETE FROM outputs WHERE step=383")
    con.close()
    try:
        journal.recover(db, identity, rows, anchor)
    except ValueError as exc:
        require("external anchor mismatch" in str(exc), "unexpected failure")
    else:
        raise ValueError("truncated journal accepted")


def rehearse(benchmark, receipt, staging):
    result = audit(benchmark, receipt, staging)
    result["display_checks"] = documents(staging)
    with TemporaryDirectory() as tmp:
        root = Path(tmp)
        with ZipFile(io.BytesIO(pinned(benchmark, BENCH))) as archive:
            for name in ("baseline.py", "journal.py", "anchor.py", "resume.py", "suite.json"):
                (root / name).write_bytes(archive.read("bridge/" + name))
            (root / "paired_analysis.py").write_bytes(archive.read("paired_analysis.py"))
        import inspect
        script = "import sys,json,sqlite3\nfrom pathlib import Path\n"
        script += inspect.getsource(require) + "\n" + inspect.getsource(simulate)
        subprocess.run([sys.executable, "-I", "-c", script + "\nsimulate(Path.cwd())"],
                       cwd=root, check=True, timeout=120)
    return dict(result, simulated_records=384, resumed_after=73, truncation_rejected=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("benchmark", "receipt", "staging"):
        parser.add_argument(name, type=Path)
    print(json.dumps(rehearse(**vars(parser.parse_args())), indent=2))
