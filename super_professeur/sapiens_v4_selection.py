"""V4 checkpoint selection on development validation only.

Never select on historical transfer tests, the matched V3 diagnostic,
or the future independent qualification set. No training on import.
"""
from collections import defaultdict
from fractions import Fraction
import re

from .sapiens_curriculum import digest
from .sapiens_curriculum_v4 import generate, validate
from .sapiens_training import audit_report

INTERVAL=32
PATIENCE=3
PIN=re.compile(r"[0-9a-f]{64}")


def metrics(report,rows):
    if not audit_report(report,rows) or report["completed"]!=len(rows):
        raise ValueError("Incomplete or unaudited development report")
    groups=defaultdict(list)
    pairs=defaultdict(list)
    for row,record in zip(rows,report["records"]):
        correct=record["correct"]
        groups[(row["family"],row["language"],row["magnitude"])].append(correct)
        pairs[row["pair_id"]].append(correct)
    if len(groups)!=8 or {len(v) for v in groups.values()}!={16}:
        raise ValueError("Unexpected development strata")
    if len(pairs)!=64 or {len(v) for v in pairs.values()}!={2}:
        raise ValueError("Incomplete contrast pairs")
    by_group={":".join(k):{"correct":sum(v),"total":len(v)}
              for k,v in sorted(groups.items())}
    return {"correct":report["correct"],"total":len(rows),
            "groups":by_group,"pairs_correct":sum(all(v) for v in pairs.values()),
            "pairs_total":len(pairs)}


def rank(m):
    worst=min(Fraction(g["correct"],g["total"]) for g in m["groups"].values())
    return worst,Fraction(m["pairs_correct"],m["pairs_total"]),Fraction(m["correct"],m["total"])


class Selector:
    """Keep baseline on ties. Stop after three evaluations without improvement."""
    def __init__(self,planned_steps):
        if type(planned_steps) is not int or planned_steps<1:
            raise ValueError("Invalid step budget")
        splits=generate()
        self.manifest=validate(splits)
        self.rows=splits["validation"]
        self.planned_steps=planned_steps
        self.history=[]
        self.best=None
        self.stale=0
        self.stopped=False

    def due(self,step):
        return type(step) is int and 0<=step<=self.planned_steps and (
            step==0 or step%INTERVAL==0 or step==self.planned_steps)

    def observe(self,step,report,adapter_sha256=None):
        if self.stopped or not self.due(step):
            raise ValueError("Evaluation outside active schedule")
        expected=0 if not self.history else min(self.history[-1]["step"]+INTERVAL,self.planned_steps)
        if step!=expected or (self.history and step<=self.history[-1]["step"]):
            raise ValueError("Missing or repeated evaluation step")
        if step==0:
            if adapter_sha256 is not None:raise ValueError("Baseline must not claim trained weights")
        elif not isinstance(adapter_sha256,str) or not PIN.fullmatch(adapter_sha256):
            raise ValueError("Trusted adapter digest required")
        m=metrics(report,self.rows)
        record={"step":step,"adapter_sha256":adapter_sha256,"report_sha256":digest(report),
                "metrics":m}
        improved=self.best is None or rank(m)>rank(self.best["metrics"])
        self.history.append(record)
        if improved:
            self.best=record
            self.stale=0
        else:self.stale+=1
        self.stopped=self.stale>=PATIENCE or step==self.planned_steps
        return {"improved":improved,"stop":self.stopped,"best_step":self.best["step"],
                "stale_evaluations":self.stale}

    def report(self):
        return {"development_corpus_sha256":self.manifest["corpus_sha256"],
                "validation_sha256":digest(self.rows),"planned_steps":self.planned_steps,
                "interval":INTERVAL,"patience":PATIENCE,"history":self.history,
                "best":self.best,"stopped":self.stopped,
                "scope":"development model selection only; independent holdout required",
                "independent_qualification":False,"automatic_promotion":False}
