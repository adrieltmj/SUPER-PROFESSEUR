"""V7 candidate exploration policy. No training entry point or promotion."""
from copy import deepcopy
from .sapiens_curriculum import digest
from .sapiens_independent import validate_hash
from .sapiens_v4_selection import grade
from .sapiens_v5_audit import evidence
from .sapiens_v6_retention import probes,method_scores
from .sapiens_v6_reinforced import reinforced_plan

TRAINING_ENABLED=False
CHECKPOINTS=(0,8,16,24)
POLICIES=("reset_on_plateau","accumulate_on_plateau")

def plan():
    # Only vary restoration policy: same examples, order, rates, supervised objective.
    p=reinforced_plan()
    return {"version":"v7-policy-pilot","parent_plan_sha256":digest(p),"policies":list(POLICIES),
            "objective":"supervised","entries":deepcopy(p["entries"]),"initial_adapter_sha256":p["initial_adapter_sha256"],
            "max_updates_per_arm":24,"max_total_updates":48,"max_job_seconds":1800,
            "checkpoints":list(CHECKPOINTS),"restore_on_any_protected_case_loss":True,
            "plateau_is_not_a_gain":True,"independent_holdout_required":True,
            "execution_authorized":False,"automatic_promotion":False}

class ExplorationGate:
    """Separate isolated exploration from strict retention. Both arms share scoring."""
    def __init__(self,policy,initial,base):
        if policy not in POLICIES:raise ValueError("Unknown policy")
        validate_hash(initial);validate_hash(base)
        self.policy=policy;self.initial=initial;self.base=base
        self.dev=deepcopy(evidence()["development"]);self.methods=deepcopy(probes())
        self.commitments=(digest(self.dev),digest(self.methods))
        self.history=[];self.selected=None;self.selected_scores=None;self.baseline_scores=None
        self.pending=None;self.finished=False;self.observed={};self.active=initial
    def observe(self,step,adapter,base,development,methods):
        validate_hash(adapter);validate_hash(base)
        if self.finished or self.pending is not None or len(self.history)>=len(CHECKPOINTS) or type(step) is not int or step!=CHECKPOINTS[len(self.history)]:
            raise ValueError("Unexpected observation or pending restoration")
        if base!=self.base or (step==0 and adapter!=self.initial):raise ValueError("Source or frozen base mismatch")
        if (digest(self.dev),digest(self.methods))!=self.commitments:raise ValueError("Evaluation changed")
        d,ds=grade(self.dev,development,adapter,self.commitments[0]);m,ms=method_scores(self.methods,methods,adapter)
        if set(d)&set(m):raise ValueError("Probe collision")
        scores={**d,**m};obs=digest([development,methods])
        if adapter in self.observed and self.observed[adapter]!=obs:raise ValueError("Nondeterministic observation")
        self.observed[adapter]=obs
        if step==0:self.baseline_scores=scores.copy()
        lost=sorted(k for k,v in self.baseline_scores.items() if v and not scores[k])
        best_lost=sorted(k for k,v in (self.selected_scores or {}).items() if v and not scores[k])
        gained=sorted(k for k,v in scores.items() if v and self.selected_scores is not None and not self.selected_scores[k])
        accepted=step==0 or (not lost and not best_lost and bool(gained))
        if accepted:
            self.selected={"step":step,"adapter_sha256":adapter};self.selected_scores=scores.copy()
        plateau=not accepted and not lost and not best_lost
        final=step==CHECKPOINTS[-1]
        restore=(adapter!=self.selected["adapter_sha256"] and (bool(lost or best_lost) or final or self.policy=="reset_on_plateau"))
        self.active=adapter
        if restore:self.pending=self.selected["adapter_sha256"]
        event={"step":step,"adapter_sha256":adapter,"base_sha256":base,"development":ds,"methods":ms,
               "baseline_lost":lost,"best_lost":best_lost,"gained":gained,"selected":accepted,"plateau":plateau,
               "restore_required":restore,"reset_optimizer":restore,"selected_step":self.selected["step"],
               "selected_adapter_sha256":self.selected["adapter_sha256"],"observations_sha256":obs,
               "candidate_snapshot_required":True,"release_ready":False}
        self.history.append(deepcopy(event));return deepcopy(event)
    def acknowledge_restore(self,adapter,base,optimizer_reset):
        if self.pending is None or adapter!=self.pending or base!=self.base or optimizer_reset is not True:raise ValueError("Unverified restoration")
        self.active=adapter;self.pending=None
        self.history[-1]["restoration"]={"adapter_sha256":adapter,"base_sha256":base,"optimizer_reset":True}
    def finish(self,adapter,base):
        # Abort/short budget cannot silently keep an exploratory plateau.
        if self.finished or self.pending is not None or len(self.history)!=len(CHECKPOINTS) or adapter!=self.selected["adapter_sha256"] or adapter!=self.active or base!=self.base:
            raise ValueError("Cannot finalize incomplete or exploratory state")
        self.finished=True
        return {"policy":self.policy,"selected":deepcopy(self.selected),"history":deepcopy(self.history),
                "release_ready":False,"automatic_promotion":False,"independent_holdout_scored":False}
