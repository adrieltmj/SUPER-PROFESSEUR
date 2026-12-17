"""Derive the local work queue from the actual roadmap. Never edits checkboxes."""
import re
from pathlib import Path

from .logos_candidate import digest, hash_file, read_json


def progress(roadmap, evidence=None):
    text = Path(roadmap).read_text(encoding="utf-8")
    rows = []
    phase, level = 0, None
    seen = set()
    for line in text.splitlines():
        if match := re.match(r"### Niveau ([456]) ", line):
            level = int(match[1])
        if match := re.match(r"#### (\d+) · (.+)", line):
            phase, title = int(match[1]), match[2]
        if not (match := re.fullmatch(r"- \[([ x])\] \*\*(L\d{3})\*\* (.+)", line)):
            continue
        check, code, task = match.groups()
        n = len(rows) + 1
        if (phase != (n-1)//5+1 or code != f"L{n:03}" or
                level != (4 if n <= 35 else 5 if n <= 65 else 6)):
            raise ValueError("invalid work order")
        signed = False
        if evidence:
            root = Path(evidence).resolve(strict=True)
            path = root / (code + ".json")
            if path.exists():
                if path.is_symlink():
                    raise ValueError("unsafe evidence path")
                record = read_json(path)
                for key in ("author", "reviewer", "revision", "command", "environment",
                            "threshold", "measurement", "date", "weights", "data"):
                    if not isinstance(record.get(key), str) or not record[key].strip():
                        raise ValueError(f"{code} missing {key}")
                if (record["author"].strip().casefold() == record["reviewer"].strip().casefold()
                        or record.get("task_sha256") != digest([code, task])):
                    raise ValueError("same reviewer or obsolete evidence")
                artifact = root / (code + ".proof")
                if (artifact.is_symlink() or not artifact.is_file() or not artifact.stat().st_size
                        or hash_file(artifact) != record.get("sha256")):
                    raise ValueError("changed or missing evidence")
                if record["sha256"] in seen:
                    raise ValueError("reused proof")
                seen.add(record["sha256"])
                signed = record.get("accepted") is True
        rows.append(dict(id=code, task=task, level=level, phase=phase, title=title,
                         task_sha256=digest([code, task]), checked=check=="x",
                         review_declared=signed))
    if len(rows) != 100:
        raise ValueError("incomplete roadmap")
    first = next((r["phase"] for r in rows if not r["checked"]), 21)
    for r in rows:
        if r["phase"] > first and r["checked"]:
            raise ValueError("premature phase approval")
        r["state"] = ("recorded" if r["checked"] else "blocked" if r["phase"] > first
                      else "review_pending" if r["review_declared"] else "open")
    return {"items": rows, "next_phase": first if first <= 20 else None,
            "remaining": sum(not r["checked"] for r in rows),
            "reviewer_identity_authenticated": False, "automatic_approval": False}
