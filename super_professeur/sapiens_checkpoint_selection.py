"""Group-disjoint development selection for the V3 pilot, never final qualification."""
from collections import defaultdict,Counter
from .sapiens_curriculum import digest
from .sapiens_curriculum_v3 import generate
from .sapiens_training import score

CHECK_INTERVAL=48
PATIENCE=1

def partition():
    splits=generate()
    buckets=defaultdict(dict)
    for row in splits["validation"]:
        buckets[(row["family"],row["language"])].setdefault(row["group"],[]).append(row)
    dev=[];final=[]
    for key,groups in sorted(buckets.items()):
        if len(groups)!=4 or any(len(g)!=3 for g in groups.values()):raise ValueError("Unexpected validation groups")
        for i,(_,rows) in enumerate(sorted(groups.items())):
            (dev if i<2 else final).extend(rows)
    if len(dev)!=48 or len(final)!=48 or {r["group"] for r in dev}&{r["group"] for r in final}:
        raise ValueError("Invalid development split")
    return {"development":dev,"final_validation":final,"transfer":splits["transfer"]}

def grade(rows,report):
    if report.get("total")!=len(rows) or not isinstance(report.get("records"),list) or len(report["records"])!=len(rows):
        raise ValueError("Incomplete development report")
    groups=defaultdict(list)
    counts=Counter()
    for row,obs in zip(rows,report["records"]):
        if obs.get("id")!=row["id"] or obs.get("completed") is not True or not isinstance(obs.get("output"),str) or len(obs["output"])>4096:
            raise ValueError("Invalid or incomplete development observation")
        correct=score(obs["output"],row)["correct"]
        groups[row["group"]].append(correct)
        counts[row["language"]]+=int(correct)
    if any(len(g)!=3 for g in groups.values()):raise ValueError("Incomplete context group")
    return {"correct":sum(sum(g) for g in groups.values()),"total":len(rows),
            "complete_groups":sum(all(g) for g in groups.values()),"groups":len(groups),
            "language_correct":dict(counts)}

class Selection:
    def __init__(self):
        self.history=[]
        self.best_step=None
        self.best_key=None
        self.stale=0

    def observe(self,step,grade_result):
        if type(step) is not int or step not in (48,96,144) or (self.history and step<=self.history[-1]["step"]):
            raise ValueError("Invalid checkpoint step")
        if grade_result["total"]!=48 or grade_result["groups"]!=16:
            raise ValueError("Wrong development suite")
        key=(grade_result["complete_groups"],grade_result["correct"])
        improved=self.best_key is None or key>self.best_key
        self.history.append({"step":step,"grade":grade_result,"improved":improved})
        if improved:
            self.best_step=step;self.best_key=key;self.stale=0
        else:self.stale+=1
        return improved,self.stale>=PATIENCE

    def manifest(self,rows,processed,stopped):
        return {"development_sha256":digest(rows),"development_examples":len(rows),
                "history":self.history,"selected_step":self.best_step,
                "executed_steps":processed,"early_stopped":stopped,
                "checkpoint_interval":CHECK_INTERVAL,"patience":PATIENCE,
                "selection_rule":"complete_context_groups_then_correct_count_then_earliest",
                "final_validation_used":False,"transfer_used":False,
                "independent_validation":False,"automatic_promotion":False}
