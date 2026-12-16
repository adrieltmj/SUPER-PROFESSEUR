"""V6 stage 06: paired retention gate and explicit restoration contract."""
from collections import Counter
from copy import deepcopy
from .sapiens_curriculum import digest
from .sapiens_independent import validate_hash
from .sapiens_v4_cache import canonical
from .sapiens_v4_balanced import normalize
from .sapiens_v4_selection import grade
from .sapiens_v5_audit import evidence
from .sapiens_v6_methods import prompt_for,grade_method
from .sapiens_v6_curriculum import sources,MICRO_BATCHES,MAX_BATCHES

PATIENCE=3

@canonical
def probes():
    """Twenty reformatted V5 development cases, not independent new problems."""
    dev=evidence()["development"]
    seen=set();rows=[]
    for r in dev:
        if r["kind"]!="indexed":continue
        key=(r["stratum"],r["language"])
        if key in seen:continue
        seen.add(key)
        for case in dev:
            if case["group"]!=r["group"]:continue
            if case["kind"]!="indexed":raise ValueError("Unexpected method probe")
            p={"split":"development","kind":"method","source_id":case["id"],
               "stratum":case["stratum"],"language":case["language"],"group":case["group"],
               "question":case["question"],"prompt":prompt_for(case),"expression":case["chosen"],
               "expected":case["expected"],"chosen":"EXPR: "+case["chosen"]+"\nANSWER: "+case["expected"]}
            p["id"]=digest(p)
            if not grade_method(p,p["chosen"])["correct"]:raise ValueError("Invalid method probe")
            rows.append(p)
    blocked={normalize(r["prompt"]) for items in sources().values() for r in items}
    final_questions={normalize(r["question"]) for r in evidence()["final"]}
    if len(rows)!=20 or len({r["id"] for r in rows})!=20 or len({normalize(r["prompt"]) for r in rows})!=20 or any(normalize(r["prompt"]) in blocked or normalize(r["question"]) in final_questions for r in rows):
        raise ValueError("Method probe overlap or coverage error")
    return rows

def method_scores(rows,report,adapter):
    if not isinstance(report,dict) or report.get("adapter_sha256")!=adapter or report.get("suite_sha256")!=digest(rows):
        raise ValueError("Method observation identity mismatch")
    records=report.get("records")
    if not isinstance(records,list) or len(records)!=len(rows):raise ValueError("Incomplete method report")
    result={};groups={}
    for r,o in zip(rows,records):
        if not isinstance(o,dict) or o.get("id")!=r["id"] or o.get("completed") is not True or not isinstance(o.get("output"),str) or not o["output"].strip() or len(o["output"])>1024:
            raise ValueError("Invalid method observation")
        ok=grade_method(r,o["output"])["correct"]
        result[r["id"]]=ok;groups.setdefault(r["group"],[]).append(ok)
    return result,{"correct":sum(result.values()),"total":len(rows),"complete_groups":sum(all(v) for v in groups.values()),"groups":len(groups)}

class RetentionGate:
    """No model calls; runner must supply actual digests and restore tensors."""
    def __init__(self,baseline_adapter_sha256,base_sha256):
        validate_hash(baseline_adapter_sha256);validate_hash(base_sha256)
        self._initial=baseline_adapter_sha256;self._base=base_sha256
        self._dev=deepcopy(evidence()["development"]);self._methods=deepcopy(probes())
        self._commitments={"development":digest(self._dev),"methods":digest(self._methods)}
        self._baseline=None;self._best=None;self._best_scores=None
        self._history=[];self._observed={};self._pending=None
        self._stale=0;self._halted=False;self._finished=False

    def observe(self,step,adapter_sha256,base_sha256,development,methods):
        validate_hash(adapter_sha256);validate_hash(base_sha256)
        if self._pending is not None or self._halted or self._finished or type(step) is not int or step!=len(self._history)*MICRO_BATCHES or step>MAX_BATCHES:
            raise ValueError("Unexpected checkpoint or unacknowledged restore")
        if base_sha256!=self._base:raise ValueError("Frozen base changed")
        if step==0 and adapter_sha256!=self._initial:raise ValueError("Wrong initial adapter")
        if digest(self._dev)!=self._commitments["development"] or digest(self._methods)!=self._commitments["methods"]:
            raise ValueError("Probe commitment changed")
        old,summary=grade(self._dev,development,adapter_sha256,self._commitments["development"])
        new,method_summary=method_scores(self._methods,methods,adapter_sha256)
        scores={**old,**new}
        if len(scores)!=len(old)+len(new):raise ValueError("Probe ID collision")
        observation=digest([development,methods])
        if adapter_sha256 in self._observed and self._observed[adapter_sha256]!=observation:
            raise ValueError("Non-deterministic evidence for identical adapter")
        baseline_lost=[];best_lost=[];gained=[]
        if step==0:
            self._baseline=scores.copy()
            selected=True
        else:
            baseline_lost=sorted(k for k,v in self._baseline.items() if v and not scores[k])
            best_lost=sorted(k for k,v in self._best_scores.items() if v and not scores[k])
            gained=sorted(k for k,v in scores.items() if v and not self._best_scores[k])
            selected=not baseline_lost and not best_lost and bool(gained)
        critical_lost=[r["id"] for r in self._dev if r["critical"] and r["id"] in best_lost]
        self._stale=0 if selected else self._stale+1
        event={"step":step,"adapter_sha256":adapter_sha256,"base_sha256":base_sha256,
               "development":summary,"methods":method_summary,"baseline_lost":baseline_lost,
               "best_lost":best_lost,"critical_lost":critical_lost,"gained":gained,
               "selected":selected,"observations_sha256":observation}
        if selected:self._best=deepcopy(event);self._best_scores=scores.copy()
        self._observed[adapter_sha256]=observation
        self._halted=self._stale>=PATIENCE or step==MAX_BATCHES
        restore=adapter_sha256!=self._best["adapter_sha256"]
        if restore:self._pending=self._best["adapter_sha256"]
        event.update({"retained_adapter_sha256":self._best["adapter_sha256"],"selected_step":self._best["step"],
                      "restore_required":restore,"reset_optimizer":restore,"halt":self._halted})
        self._history.append(deepcopy(event))
        return deepcopy(event)

    def acknowledge_restore(self,actual_adapter_sha256,actual_base_sha256,optimizer_reset):
        validate_hash(actual_adapter_sha256);validate_hash(actual_base_sha256)
        if self._pending is None or actual_adapter_sha256!=self._pending or actual_base_sha256!=self._base or optimizer_reset is not True:
            raise ValueError("Restore or optimizer reset not verified")
        self._history[-1]["restoration"]={"adapter_sha256":actual_adapter_sha256,"base_sha256":actual_base_sha256,"optimizer_reset":True}
        self._pending=None

    def finish(self,actual_adapter_sha256,actual_base_sha256,reason):
        validate_hash(actual_adapter_sha256);validate_hash(actual_base_sha256)
        if self._finished or self._pending is not None or self._best is None or actual_adapter_sha256!=self._best["adapter_sha256"] or actual_base_sha256!=self._base:
            raise ValueError("Cannot finalize unverified state")
        if reason not in ("patience_or_budget","curriculum_exhausted","authorized_budget","safe_abort") or (reason=="patience_or_budget")!=self._halted:
            raise ValueError("Invalid termination reason")
        self._finished=True;self._halted=True;self._reason=reason

    def manifest(self):
        return {"commitments":self._commitments.copy(),"initial_adapter_sha256":self._initial,
                "base_sha256":self._base,"selected_step":None if self._best is None else self._best["step"],
                "selected_adapter_sha256":None if self._best is None else self._best["adapter_sha256"],
                "history":deepcopy(self._history),"stale":self._stale,"halted":self._halted,
                "restore_pending":self._pending is not None,"finalized":self._finished,
                "stop_reason":getattr(self,"_reason",None),"patience":PATIENCE,
                "protected_development_cases":len(self._dev),"method_probes":len(self._methods),
                "final_holdout_scored":False,"training_performed_by_gate":False,
                "independent_retention_verified":False,"release_ready":False}
