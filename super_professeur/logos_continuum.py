"""Bounded continual-learning journal. Development diagnostics only.

No training, checkpoint loading, GPU start, or model promotion occurs here.
A model fingerprint is an operator-supplied identifier, not verified weights.
"""
import hashlib
import json
import re
import sqlite3
from contextlib import closing
from .logos_adaptive import _answer, plan
from .logos_teacher import pack_curriculum, verified_examples

MAX_CYCLES = 8
MAX_EXAMPLES = 384

def _json(value):
    return json.dumps(value,sort_keys=True,separators=(",",":"),ensure_ascii=False)

def _fingerprint(value):
    if type(value) is not str or not re.fullmatch(r"[0-9a-f]{64}",value):
        raise ValueError("Model SHA-256 identifier required")
    return value

def snapshot(predictions):
    probes=verified_examples(pack_curriculum()["validation"],"validation")
    if type(predictions) is not dict or set(predictions)!={r["id"] for r in probes}:
        raise ValueError("Complete development probe predictions required")
    if any(type(v) is not str or len(v)>128 for v in predictions.values()):
        raise ValueError("Invalid prediction")
    return {r["id"]:{"topic":r["topic"],"language":r["language"],
                      "correct":_answer(predictions[r["id"]],r["topic"])==_answer(r["expected"],r["topic"])}
            for r in probes}

def compare(before,after):
    if set(before)!=set(after):
        raise ValueError("Different probe sets")
    gains=[k for k in before if not before[k]["correct"] and after[k]["correct"]]
    regressions=[k for k in before if before[k]["correct"] and not after[k]["correct"]]
    return {"before_correct":sum(r["correct"] for r in before.values()),
            "after_correct":sum(r["correct"] for r in after.values()),
            "gains":sorted(gains),"regressions":sorted(regressions),
            "eligible_for_independent_review":bool(gains) and not regressions,
            "automatic_promotion":False}

class Continuum:
    def __init__(self,path):
        self.path=str(path)
        if not self.path or self.path==":memory:":
            raise ValueError("Persistent path required")
        with closing(self._connect()) as db,db:
            db.execute("""CREATE TABLE IF NOT EXISTS logos_cycles(
                id TEXT PRIMARY KEY, baseline TEXT NOT NULL, before TEXT NOT NULL,
                lesson_ids TEXT NOT NULL, budget INTEGER NOT NULL,
                status TEXT NOT NULL CHECK(status IN ('pending','reviewed','abandoned')),
                candidate TEXT, report TEXT)""")
    def _connect(self):
        db=sqlite3.connect(self.path,timeout=5)
        db.row_factory=sqlite3.Row
        return db

    def propose(self,baseline,predictions,budget=32):
        _fingerprint(baseline)
        before=snapshot(predictions)
        if all(r["correct"] for r in before.values()):
            raise ValueError("No observed gaps; use independent evaluation before further training")
        chosen=plan(predictions,budget)["selected"]
        ids=[r["id"] for r in chosen]
        cycle_id=hashlib.sha256(_json([baseline,before,ids]).encode()).hexdigest()
        with closing(self._connect()) as db,db:
            db.execute("BEGIN IMMEDIATE")
            count,total,pending=db.execute("SELECT count(*),coalesce(sum(budget),0),coalesce(sum(status='pending'),0) FROM logos_cycles").fetchone()
            if pending:
                raise ValueError("Resolve pending cycle first")
            if count>=MAX_CYCLES or total+budget>MAX_EXAMPLES:
                raise ValueError("Journal budget exhausted")
            if db.execute("SELECT 1 FROM logos_cycles WHERE id=?",(cycle_id,)).fetchone():
                raise ValueError("Identical cycle already recorded")
            db.execute("INSERT INTO logos_cycles(id,baseline,before,lesson_ids,budget,status) VALUES(?,?,?,?,?,'pending')",
                       (cycle_id,baseline,_json(before),_json(ids),budget))
        return {"cycle_id":cycle_id,"baseline":baseline,"selected":chosen,
                "examples":budget,"training_performed":False,"automatic_promotion":False}

    def review(self,cycle_id,candidate,predictions):
        _fingerprint(cycle_id)
        _fingerprint(candidate)
        after=snapshot(predictions)
        with closing(self._connect()) as db,db:
            db.execute("BEGIN IMMEDIATE")
            row=db.execute("SELECT * FROM logos_cycles WHERE id=?",(cycle_id,)).fetchone()
            if row is None or row["status"]!="pending":
                raise ValueError("No pending cycle")
            if candidate==row["baseline"]:
                raise ValueError("Candidate must have a distinct identifier")
            report=compare(json.loads(row["before"]),after)
            report.update(cycle_id=cycle_id,baseline=row["baseline"],candidate=candidate,
                          scope="development probes only",held_out_used=False)
            db.execute("UPDATE logos_cycles SET status='reviewed',candidate=?,report=? WHERE id=?",
                       (candidate,_json(report),cycle_id))
        return report

    def abandon(self,cycle_id):
        _fingerprint(cycle_id)
        with closing(self._connect()) as db,db:
            cur=db.execute("UPDATE logos_cycles SET status='abandoned' WHERE id=? AND status='pending'",(cycle_id,))
            if cur.rowcount!=1:
                raise ValueError("No pending cycle")

    def history(self):
        with closing(self._connect()) as db:
            rows=db.execute("SELECT id,baseline,candidate,budget,status,report FROM logos_cycles ORDER BY rowid").fetchall()
        return [{**dict(r),"report":json.loads(r["report"]) if r["report"] else None} for r in rows]
