"""V7 stage 06: progressive, group-disjoint curriculum planning and feedback.
No optimizer, model load, workflow dispatch, or authorization.
"""
from collections import Counter,defaultdict
from copy import deepcopy
from fractions import Fraction
from .sapiens_curriculum import digest
from .sapiens_independent import number,validate_hash
from .sapiens_v4_cache import canonical
from .sapiens_v5_retention import anchors,anchor_pairs
from .sapiens_v6_methods import grade_method
from .sapiens_v7_corpus import generate,audit

TRAINING_ENABLED=False
LEVELS=(("flow",),("inventory","net_revenue","percentage","capacity","uncertainty"),("weighted_mean",))
MAX_STEPS=84

@canonical
def curriculum():
    rows=generate()
    grouped=defaultdict(lambda:defaultdict(list))
    for r in rows:grouped[r["family"]][r["group"]].append(r)
    train=[];feedback=[];stages=[];pairs=anchor_pairs()
    offset=0
    for level,families in enumerate(LEVELS):
        batches=[];checks=[]
        for family in families:
            groups=grouped[family]
            keys=sorted(groups,key=lambda k:digest(["v7-feedback-split-1",k]))
            if len(keys)!=8:raise ValueError("Unexpected family group count")
            for k in keys[:2]:
                for row in groups[k]:
                    r=deepcopy(row);r["split"]="curriculum_feedback";r["source_id"]=row["id"]
                    r.pop("id");r["id"]=digest(r);feedback.append(r);checks.append(r["id"])
            for k in keys[2:]:
                group=groups[k];train.extend(group)
                for variant in (0,1):
                    ids=[next(r["id"] for r in group if r["language"]==l and r["variant"]==variant) for l in ("en","fr")]
                    batch=deepcopy(pairs[offset])+[{"source":"v7_corrective","id":i} for i in ids]
                    shift=offset%4;batch=batch[shift:]+batch[:shift]
                    offset+=1;batches.append({"step":offset,"examples":batch})
        stages.append({"level":level,"families":list(families),"batches":batches,"feedback_ids":checks})
    if offset!=MAX_STEPS or len(train)!=168 or len(feedback)!=56:raise ValueError("Incorrect partition size")
    if {r["group"] for r in train}&{r["group"] for r in feedback}:raise ValueError("Group leakage")
    old=anchors()
    lookup={(k,r["id"]) for k,v in old.items() for r in v}|{("v7_corrective",r["id"]) for r in train}
    exposures=[(x["source"],x["id"]) for s in stages for b in s["batches"] for x in b["examples"]]
    if len(exposures)!=336 or len(set(exposures))!=336 or not set(exposures)<=lookup:
        raise ValueError("Invalid training exposure")
    return {"version":"v7-progressive-1","parent_corpus_sha256":audit(rows)["corpus_sha256"],
            "train":train,"feedback":feedback,"stages":stages,"anchor_sha256":digest(old),
            "max_steps":MAX_STEPS,"training_authorized":False,"changes_policy_pilot":False}

def correct(row,output):
    if row["kind"]=="method":return grade_method(row,output)["correct"]
    if row["kind"]=="exact":return output.strip()==row["expected"]
    if row["kind"]=="rational":
        try:return number(output)==number(row["expected"])
        except ValueError:return False
    raise ValueError("Unknown feedback kind")

class Progression:
    """Stage gate for a later runner: feedback is not independent qualification."""
    def __init__(self):
        self._plan=curriculum();self.commitment=digest(self._plan)
        self._feedback={r["id"]:r for r in self._plan["feedback"]}
        self._level=0;self._pending=None;self._history=[];self._stop=None
    def next_stage(self):
        if self._stop is not None or self._pending is not None:raise ValueError("No new stage allowed")
        if digest(self._plan)!=self.commitment:raise ValueError("Curriculum changed")
        stage=deepcopy(self._plan["stages"][self._level])
        rows=[deepcopy(self._feedback[k]) for k in stage["feedback_ids"]]
        self._pending=(stage,rows)
        return {"level":stage["level"],"batches":deepcopy(stage["batches"]),
                "feedback_sha256":digest(rows),"feedback":deepcopy(rows),
                "training_authorized":False}
    def observe(self,report,retained_adapter_sha256):
        if self._pending is None or self._stop is not None:raise ValueError("No stage awaiting feedback")
        validate_hash(retained_adapter_sha256)
        stage,rows=self._pending
        if not isinstance(report,dict) or report.get("suite_sha256")!=digest(rows) or report.get("completed_batches_sha256")!=digest(stage["batches"]):
            raise ValueError("Feedback identity mismatch")
        observed=report.get("adapter_sha256");validate_hash(observed)
        records=report.get("records")
        if not isinstance(records,list) or len(records)!=len(rows):raise ValueError("Incomplete feedback")
        scores=defaultdict(list);groups=defaultdict(list);unknown=[];answerable=[]
        for r,o in zip(rows,records):
            if not isinstance(o,dict) or o.get("id")!=r["id"] or o.get("completed") is not True or not isinstance(o.get("output"),str) or not o["output"].strip() or len(o["output"])>1024:
                raise ValueError("Invalid feedback observation")
            ok=correct(r,o["output"])
            scores[r["family"],r["language"]].append(ok)
            groups[r["family"],r["group"]].append(ok)
            if r["family"]=="uncertainty":(unknown if r["expected"]=="UNKNOWN" else answerable).append(ok)
        checks={}
        for f in stage["families"]:
            en=scores[f,"en"];fr=scores[f,"fr"]
            if len(en)!=4 or len(fr)!=4:raise ValueError("Wrong feedback coverage")
            checks[f]={"correct":sum(en)+sum(fr),"total":8,"en_correct":sum(en),"fr_correct":sum(fr),
                       "complete_groups":sum(all(v) for (family,_),v in groups.items() if family==f)}
            checks[f]["passed"]=sum(en)+sum(fr)>=7 and min(sum(en),sum(fr))>=3
        if unknown or answerable:
            if len(unknown)!=4 or len(answerable)!=4:raise ValueError("Wrong uncertainty coverage")
            checks["uncertainty"].update({"unknown_correct":sum(unknown),"answerable_correct":sum(answerable)})
            checks["uncertainty"]["passed"] &= min(sum(unknown),sum(answerable))>=3
        rollback=observed!=retained_adapter_sha256
        passed=not rollback and all(x["passed"] for x in checks.values())
        event={"level":self._level,"completed_steps_claimed":stage["batches"][-1]["step"],
               "feedback_sha256":digest(report),"observed_adapter_sha256":observed,
               "retained_adapter_sha256":retained_adapter_sha256,"rollback":rollback,"skills":checks,"passed":passed}
        self._history.append(deepcopy(event));self._pending=None
        if not passed:self._stop="rollback" if rollback else "insufficient_feedback"
        else:
            self._level+=1
            if self._level==len(LEVELS):self._stop="curriculum_complete"
        return deepcopy(event)
    def manifest(self):
        return {"plan_sha256":self.commitment,"levels_passed":self._level,"history":deepcopy(self._history),
                "stop_reason":self._stop,"feedback_pending":self._pending is not None,
                "independent_mastery_verified":False,"training_performed_by_gate":False,
                "automatic_promotion":False,"release_ready":False}

def audit_plan():
    p=curriculum()
    return {"plan_sha256":digest(p),"training_examples":len(p["train"]),"feedback_examples":len(p["feedback"]),
            "training_groups":len({r["group"] for r in p["train"]}),"feedback_groups":len({r["group"] for r in p["feedback"]}),
            "stages":[{"level":s["level"],"families":s["families"],"updates":len(s["batches"]),"feedback":len(s["feedback_ids"])} for s in p["stages"]],
            "anchor_exposures":168,"total_exposures":336,"max_steps":MAX_STEPS,
            "group_overlap":0,"feedback_threshold_per_family":"7/8","per_language_minimum":"3/4",
            "independent_mastery_verified":False,"changes_policy_pilot":False,"training_authorized":False}
