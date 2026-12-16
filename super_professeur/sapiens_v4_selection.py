"""V4 development-only checkpoint selection; no training or automatic promotion."""
from collections import Counter, defaultdict
from fractions import Fraction
from .sapiens_curriculum import digest
from .sapiens_independent import number, validate_hash
from .sapiens_training import score

STRATA=("arithmetic","science","semantics","composition","robustness","retention","direct")
STEPS=(0,52,104,156,208)
PATIENCE=2

def validate_suite(rows, commitment, forbidden_prompts):
    validate_hash(commitment)
    if not isinstance(rows,list) or not 28<=len(rows)<=512 or digest(rows)!=commitment:
        raise ValueError("Invalid development commitment")
    if not isinstance(forbidden_prompts,(set,frozenset)) or not forbidden_prompts:
        raise ValueError("Training and heldout prompt exclusions required")
    seen=set();ids=set();coverage=Counter();groups=defaultdict(list)
    for r in rows:
        if not isinstance(r,dict) or r.get("split")!="development" or r.get("stratum") not in STRATA or r.get("language") not in ("en","fr"):
            raise ValueError("Invalid development row")
        if r.get("kind") not in ("indexed","rational","exact") or type(r.get("critical")) is not bool:
            raise ValueError("Invalid answer format")
        for k in ("id","group","question","prompt","expected"):
            if not isinstance(r.get(k),str) or not r[k].strip() or len(r[k])>4096:raise ValueError("Invalid development field")
        validate_hash(r["id"])
        if r["id"]!=digest({k:v for k,v in r.items() if k!="id"}):raise ValueError("Development record hash mismatch")
        if r["kind"]=="rational":number(r["expected"])
        if r["kind"]=="indexed":
            if not isinstance(r.get("chosen"),str) or not score(r["chosen"],r)["correct"]:raise ValueError("Invalid indexed target")
        text=" ".join(r["prompt"].casefold().split())
        if text in seen or text in forbidden_prompts or r["id"] in ids:raise ValueError("Development overlap")
        seen.add(text);ids.add(r["id"]);coverage[r["stratum"],r["language"]]+=1
        groups[r["group"]].append(r)
    if len(coverage)!=14 or min(coverage.values())<2:raise ValueError("Insufficient development coverage")
    for g in groups.values():
        if len({(r["stratum"],r["language"]) for r in g})!=1:raise ValueError("Group spans strata")
    if not any(r["critical"] for r in rows):raise ValueError("Missing critical checks")

def grade(rows,report,adapter_sha256,commitment):
    validate_hash(adapter_sha256)
    if not isinstance(report,dict) or report.get("suite_sha256")!=commitment or report.get("adapter_sha256")!=adapter_sha256:
        raise ValueError("Observation commitment mismatch")
    records=report.get("records")
    if not isinstance(records,list) or len(records)!=len(rows):raise ValueError("Incomplete development observations")
    correct={}
    for r,o in zip(rows,records):
        if not isinstance(o,dict) or o.get("id")!=r["id"] or o.get("completed") is not True or not isinstance(o.get("output"),str) or not o["output"].strip() or len(o["output"])>4096:
            raise ValueError("Invalid or incomplete observation")
        text=o["output"]
        if r["kind"]=="indexed":ok=score(text,r)["correct"]
        elif r["kind"]=="exact":ok=text.strip()==r["expected"]
        else:
            try:ok=number(text)==number(r["expected"])
            except ValueError:ok=False
        correct[r["id"]]=bool(ok)
    buckets=defaultdict(list);groups=defaultdict(list)
    for r in rows:
        buckets[r["stratum"],r["language"]].append(correct[r["id"]])
        groups[r["group"]].append(correct[r["id"]])
    rates=[Fraction(sum(v),len(v)) for v in buckets.values()]
    critical=sum(r["critical"] and not correct[r["id"]] for r in rows)
    return correct,{"correct":sum(correct.values()),"total":len(rows),
                    "complete_groups":sum(all(v) for v in groups.values()),"groups":len(groups),
                    "worst_stratum_language_rate":str(min(rates)),
                    "macro_rate":str(sum(rates)/len(rates)),"critical_failures":critical}

def rank(summary):
    return (-summary["critical_failures"],Fraction(summary["worst_stratum_language_rate"]),
            Fraction(summary["macro_rate"]),summary["complete_groups"],summary["correct"])

class Selection:
    """Reject any regression on a previously correct baseline development case."""
    def __init__(self,rows,commitment,forbidden_prompts):
        validate_suite(rows,commitment,forbidden_prompts)
        self.rows=tuple(dict(r) for r in rows)
        self.commitment=commitment
        self.history=[];self.baseline=None;self.best=None;self.best_key=None;self.stale=0;self.halted=False

    def observe(self,step,adapter_sha256,report):
        if self.halted or type(step) is not int or len(self.history)>=len(STEPS) or step!=STEPS[len(self.history)]:
            raise ValueError("Unexpected checkpoint step")
        if digest(list(self.rows))!=self.commitment:raise ValueError("Development rows changed")
        correct,summary=grade(self.rows,report,adapter_sha256,self.commitment)
        if not self.history:self.baseline=correct.copy()
        lost=sum(v and not correct[k] for k,v in self.baseline.items())
        eligible=lost==0
        key=rank(summary)
        improved=eligible and (self.best_key is None or key>self.best_key)
        entry={"step":step,"adapter_sha256":adapter_sha256,"summary":summary,
               "baseline_correct_losses":lost,"eligible":eligible,"selected_at_step":improved}
        self.history.append(entry)
        if improved:
            self.best=dict(entry);self.best_key=key;self.stale=0
        else:self.stale+=1
        self.halted=self.stale>=PATIENCE or step==STEPS[-1]
        return {"improved":improved,"halt":self.halted,"selected_step":self.best["step"]}

    def verify_restored(self,actual_sha256):
        validate_hash(actual_sha256)
        if self.best is None or actual_sha256!=self.best["adapter_sha256"]:
            raise ValueError("Restored checkpoint digest mismatch")
        return True

    def manifest(self):
        if not self.history:raise ValueError("Missing baseline")
        return {"development_sha256":self.commitment,"history":self.history,
                "selected_step":self.best["step"],"selected_adapter_sha256":self.best["adapter_sha256"],
                "baseline_retained":self.best["step"]==0,"halted":self.halted,
                "selection_rule":"no_baseline_case_loss_then_critical_worst_macro_groups_total_earliest",
                "final_holdout_used":False,"training_performed":False,
                "independent_validation":False,"automatic_promotion":False,"release_ready":False}
