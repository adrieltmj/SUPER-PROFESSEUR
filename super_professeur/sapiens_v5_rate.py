"""V5 stage 04: bounded learning-rate controller; no optimizer or model calls."""
import math
from copy import deepcopy
from statistics import mean
from .sapiens_curriculum import digest

MAX_STEPS=184
CHECK_INTERVAL=46
WARMUP_STEPS=8
INITIAL_RATE=0.0001
MIN_RATE=0.0000125
PATIENCE=2

class RateController:
    """Consume verified checkpoint decisions; caller must enforce restoration."""
    def __init__(self):
        self._ceiling=INITIAL_RATE
        self._completed=0
        self._history=[]
        self._rates=[]
        self._stale=0
        self._halted=False
        self._restore_pending=False

    def rate(self,step):
        # Step is the next optimizer step, numbered from one.
        if self._halted or self._restore_pending or type(step) is not int or step!=len(self._rates)+1 or step>min(self._completed+CHECK_INTERVAL,MAX_STEPS):
            raise ValueError("Unexpected optimizer step or pending checkpoint")
        value=self._ceiling*min(1.0,0.5+0.5*(step-1)/(WARMUP_STEPS-1))
        value=max(MIN_RATE,value)
        self._rates.append(value)
        return value

    def observe(self,step,losses,baseline_losses,critical_regressions,improved,*,best_losses=0):
        if self._halted or self._restore_pending or type(step) is not int or step!=self._completed+CHECK_INTERVAL or step!=len(self._rates):
            raise ValueError("Unexpected checkpoint")
        if not isinstance(losses,list) or len(losses)!=CHECK_INTERVAL or any(type(x) not in (int,float) or not math.isfinite(x) or x<0 for x in losses):
            raise ValueError("Invalid loss evidence; runner must abort safely")
        if any(type(x) is not int or x<0 for x in (baseline_losses,critical_regressions,best_losses)) or type(improved) is not bool or (improved and (baseline_losses or critical_regressions or best_losses)):
            raise ValueError("Invalid checkpoint decision")
        regression=bool(baseline_losses or critical_regressions or best_losses)
        previous=self._ceiling
        if improved:self._stale=0
        else:
            self._stale+=1
            self._ceiling=max(MIN_RATE,self._ceiling/2)
        self._completed=step
        self._halted=self._stale>=PATIENCE or step==MAX_STEPS
        self._restore_pending=regression and not self._halted
        event={"step":step,"mean_loss":mean(losses),"losses_sha256":digest(losses),
               "baseline_losses":baseline_losses,"best_losses":best_losses,"critical_regressions":critical_regressions,
               "improved":improved,"previous_ceiling":previous,"next_ceiling":self._ceiling,
               "restore_best":regression or self._halted,"reset_optimizer":regression and not self._halted,
               "halt":self._halted}
        self._history.append(event)
        return deepcopy(event)

    def acknowledge_restore(self,actual_sha256,expected_sha256,optimizer_reset):
        from .sapiens_independent import validate_hash
        if not self._restore_pending or optimizer_reset is not True:raise ValueError("Restore not acknowledged")
        validate_hash(actual_sha256);validate_hash(expected_sha256)
        if actual_sha256!=expected_sha256:raise ValueError("Restored adapter mismatch")
        self._restore_pending=False

    def manifest(self):
        return {"initial_rate":INITIAL_RATE,"minimum_rate":MIN_RATE,"warmup_steps":WARMUP_STEPS,
                "max_steps":MAX_STEPS,"check_interval":CHECK_INTERVAL,"patience":PATIENCE,
                "rates":list(self._rates),"rates_sha256":digest(self._rates),"history":deepcopy(self._history),
                "completed_checkpoint":self._completed,"halted":self._halted,
                "restore_pending":self._restore_pending,"final_restore_required":self._halted,
                "training_performed_by_controller":False,"optimal_rate_verified":False,"release_ready":False}
