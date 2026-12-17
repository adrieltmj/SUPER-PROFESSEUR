"""Local research session, bounded across restarts. No background workers."""
import json
import os
from pathlib import Path
import sqlite3
import time
from contextlib import contextmanager

from .logos_candidate import digest
from .scientific_orchestration import validate_plan, execute_plan, summarize_report


@contextmanager
def _locked(path):
    db = sqlite3.connect(Path(path).resolve().as_uri() + "?mode=rw", uri=True, timeout=2)
    try:
        db.execute("BEGIN IMMEDIATE")
        yield db
        db.commit()
    finally:
        db.close()


def start(path, question, *, calls, seconds):
    if not isinstance(question, str) or not 1 <= len(question.strip()) <= 3000:
        raise ValueError("invalid question")
    if type(calls) is not int or not 1 <= calls <= 120 or type(seconds) is not int or not 1 <= seconds <= 900:
        raise ValueError("invalid session budget")
    os.close(os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600))
    with _locked(path) as db:
        db.execute("CREATE TABLE mission(question TEXT, budget INTEGER, deadline REAL, state TEXT)")
        db.execute("CREATE TABLE runs(id INTEGER PRIMARY KEY, plan TEXT, plan_hash TEXT UNIQUE, "
                   "charge INTEGER, result TEXT)")
        db.execute("INSERT INTO mission VALUES (?,?,?,?)", (question, calls, time.time()+seconds, "ready"))
    return status(path)


def status(path):
    with _locked(path) as db:
        question, cap, deadline, state = db.execute("SELECT * FROM mission").fetchone()
        used = 0
        history = []
        for i, plan, checksum, charge, result in db.execute("SELECT * FROM runs ORDER BY id"):
            steps = json.loads(plan)
            if digest(steps) != checksum or charge != len(steps) + sum("correction" in s for s in steps):
                raise ValueError("invalid plan ledger")
            used += charge
            entry = {"id": i, "plan": steps, "reserved": charge, "result": None}
            if result:
                report = json.loads(result)
                summarize_report(report)
                if report["plan_sha256"] != checksum:
                    raise ValueError("plan/report mismatch")
                entry["result"] = report
            history.append(entry)
        if state == "ready" and (used >= cap or time.time() >= deadline):
            state = "exhausted"
        return {"state": state, "question": question, "remaining": cap-used,
                "deadline": deadline, "history": history, "ledger_sha256": digest(history),
                "automatic_restart": False, "network_authorized": False,
                "training_authorized": False, "scientific_claim_certified": False}


def control(path, action):
    """Never refund a reservation. An interrupted run needs explicit reconciliation."""
    permitted = {"pause": ({"ready", "running"}, "paused"), "stop": ({"ready", "paused", "running"}, "stopped"),
                 "resume": ({"paused"}, "ready")}
    if action not in permitted:
        raise ValueError("invalid control")
    source, dest = permitted[action]
    with _locked(path) as db:
        state = db.execute("SELECT state FROM mission").fetchone()[0]
        if state not in source:
            raise ValueError("invalid transition")
        if action == "resume" and db.execute("SELECT 1 FROM runs WHERE result IS NULL").fetchone():
            raise ValueError("unresolved reservation, never retry automatically")
        db.execute("UPDATE mission SET state=?", (dest,))
    return status(path)


def advance(path, steps, *, allow_execution=False):
    if allow_execution is not True:
        raise PermissionError("explicit execution required")
    # Freeze before validating, then reserve the worst case in a separate transaction.
    raw = json.dumps(steps, ensure_ascii=False, allow_nan=False)
    steps = json.loads(raw)
    plan_hash = validate_plan(steps)["plan_sha256"]
    charge = len(steps) + sum("correction" in s for s in steps)
    status(path)
    with _locked(path) as db:
        cap, deadline, state = db.execute("SELECT budget,deadline,state FROM mission").fetchone()
        used = db.execute("SELECT coalesce(sum(charge),0) FROM runs").fetchone()[0]
        if state != "ready" or used + charge > cap or time.time() >= deadline:
            raise PermissionError("session stopped or budget exhausted")
        if db.execute("SELECT 1 FROM runs WHERE plan_hash=?", (plan_hash,)).fetchone():
            raise ValueError("duplicate plan")
        db.execute("UPDATE mission SET state='running'")
        db.execute("INSERT INTO runs(plan,plan_hash,charge) VALUES(?,?,?)", (raw,plan_hash,charge))

    def permitted():
        with _locked(path) as db:
            return time.time() < deadline and db.execute("SELECT state FROM mission").fetchone()[0] == "running"

    report = execute_plan(steps, allow_execution=True, continue_if=permitted)
    summarize_report(report)
    with _locked(path) as db:
        db.execute("UPDATE runs SET result=? WHERE plan_hash=?", (json.dumps(report),plan_hash))
        next_state = "ready" if report["status"] == "execution_complete" else "paused"
        db.execute("UPDATE mission SET state=? WHERE state='running'", (next_state,))
    return status(path)
