"""V7 stage 07: cumulative consolidation of retained skills.
Pure evidence gate; no model, optimizer, training authorization or promotion.
"""
from copy import deepcopy
from .sapiens_curriculum import digest
from .sapiens_independent import validate_hash
from .sapiens_v4_selection import grade
from .sapiens_v5_audit import evidence
from .sapiens_v6_retention import probes,method_scores
from .sapiens_v7_progression import Progression,curriculum,correct
from .sapiens_v6_r1_result import raw_digest

TRAINING_ENABLED=False

def verify_snapshot(path,reference,expected):
    """Verify actual finite tensor bytes, shape and dtype against trusted reference."""
    validate_hash(expected)
    if not reference or any(v[0]!="F32" for v in reference.values()):
        raise ValueError("Invalid reference precision")
    actual=raw_digest(path,reference)
    if actual!=expected:raise ValueError("Snapshot identity mismatch")
    return actual

class Consolidation:
    """Guard the historical baseline and every previously passed internal skill."""
    def __init__(self,initial,base):
        validate_hash(initial);validate_hash(base)
        self._initial=initial;self._base=base;self._selected=initial
        self._progress=Progression();self._plan=curriculum()
        self._dev=evidence()["development"];self._methods=probes()
        self._commitments=(digest(self._dev),digest(self._methods),digest(self._plan))
        self._protected={};self._known={};self._past=[]
        self._pending=None;self._restore=None;self._history=[]
        self._started=False;self._stopped=False
    def _record(self,suite,rows,report,adapter,grader):
        if not isinstance(report,dict) or report.get("adapter_sha256")!=adapter or report.get("suite_sha256")!=digest(rows):
            raise ValueError("Wrong observation identity")
        records=report.get("records")
        if not isinstance(records,list) or len(records)!=len(rows):raise ValueError("Incomplete observation")
        scores={};new={}
        for r,o in zip(rows,records):
            if not isinstance(o,dict) or o.get("id")!=r["id"] or o.get("completed") is not True or not isinstance(o.get("output"),str) or not o["output"].strip() or len(o["output"])>4096:
                raise ValueError("Invalid observation")
            key=(suite,r["id"]);identity=(adapter,key);output=o["output"]
            if identity in self._known and self._known[identity]!=output:raise ValueError("Inconsistent output for identical adapter")
            new[identity]=output;scores[key]=bool(grader(r,o))
        return scores,new
    def _historical(self,adapter,development,methods):
        if (digest(self._dev),digest(self._methods),digest(self._plan))!=self._commitments:
            raise ValueError("Protected suite changed")
        d,_=grade(self._dev,development,adapter,self._commitments[0])
        m,_=method_scores(self._methods,methods,adapter)
        ds,dk=self._record("development",self._dev,development,adapter,lambda r,o:d[r["id"]])
        ms,mk=self._record("methods",self._methods,methods,adapter,lambda r,o:m[r["id"]])
        return {**ds,**ms},{**dk,**mk}
    def baseline(self,adapter,base,development,methods):
        if self._started or adapter!=self._initial or base!=self._base:raise ValueError("Wrong baseline")
        scores,known=self._historical(adapter,development,methods)
        self._known.update(known);self._protected={k for k,v in scores.items() if v}
        self._started=True
        return {"protected_cases":len(self._protected),"observations_sha256":digest([development,methods]),"adapter_sha256":adapter}
    def next_stage(self):
        if not self._started or self._stopped or self._pending is not None or self._restore is not None:
            raise ValueError("Stage blocked")
        s=self._progress.next_stage()
        cumulative=deepcopy(self._past+s["feedback"])
        self._pending=(deepcopy(s),cumulative)
        return {"stage":deepcopy(s),"cumulative_feedback":deepcopy(cumulative),
                "cumulative_feedback_sha256":digest(cumulative),"initial_adapter_sha256":self._selected,
                "training_authorized":False}
    def observe(self,adapter,base,development,methods,feedback,completed_batches_sha256):
        validate_hash(adapter)
        if self._pending is None or self._restore is not None or self._stopped or base!=self._base:
            raise ValueError("Unexpected candidate or changed frozen base")
        s,rows=self._pending
        if completed_batches_sha256!=digest(s["batches"]):raise ValueError("Incomplete planned batch journal")
        scores,known=self._historical(adapter,development,methods)
        fs,fk=self._record("curriculum",rows,feedback,adapter,lambda r,o:correct(r,o["output"]))
        scores.update(fs);known.update(fk)
        lost=self._protected-{k for k,v in scores.items() if v}
        current={"suite_sha256":s["feedback_sha256"],"adapter_sha256":adapter,
                 "completed_batches_sha256":completed_batches_sha256,
                 "records":deepcopy(feedback["records"][len(self._past):])}
        # Progression owns the current-stage thresholds. A regression cannot advance it.
        progress=self._progress.observe(current,self._selected if lost else adapter)
        accepted=not lost and progress["passed"]
        gained={k for k,v in scores.items() if v}-self._protected
        previous=self._selected
        if accepted:
            self._selected=adapter;self._protected.update(k for k,v in scores.items() if v)
            self._past=deepcopy(rows)
            if self._progress.manifest()["stop_reason"]=="curriculum_complete":self._stopped=True
        else:
            self._stopped=True
            if adapter!=previous:self._restore=previous
        self._known.update(known);self._pending=None
        event={"level":s["level"],"candidate_sha256":adapter,"retained_sha256":self._selected,
               "candidate_snapshot_required":True,"accepted":accepted,
               "protected_losses":[list(k) for k in sorted(lost)],
               "new_correct_cases":len(gained),"new_cases_retained":len(gained) if accepted else 0,
               "protected_cases":len(self._protected),"cumulative_feedback_cases":len(rows),
               "restore_required":self._restore is not None,"progression":progress,
               "observation_sha256":digest([development,methods,feedback]),
               "release_ready":False}
        self._history.append(deepcopy(event));return deepcopy(event)
    def acknowledge_restore(self,adapter,base,optimizer_reset):
        if self._restore is None or adapter!=self._restore or base!=self._base or optimizer_reset is not True:
            raise ValueError("Unverified restoration")
        self._restore=None;self._history[-1]["restoration"]={"adapter_sha256":adapter,"base_sha256":base,"optimizer_reset":True}
    def finish(self,adapter,base):
        if not self._stopped or self._pending is not None or self._restore is not None or adapter!=self._selected or base!=self._base:
            raise ValueError("Incomplete or unsafe consolidation")
        return {"retained_adapter_sha256":adapter,"base_sha256":base,"history":deepcopy(self._history),
                "protected_cases":len(self._protected),"all_levels_passed":all(x["accepted"] for x in self._history) and len(self._history)==3,
                "independent_qualification":False,"automatic_promotion":False,"release_ready":False}
