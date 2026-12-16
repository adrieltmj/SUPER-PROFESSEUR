"""V5 stage 07: strict paired checkpoint selection and rate coordination."""
from copy import deepcopy
from fractions import Fraction
from .sapiens_curriculum import digest
from .sapiens_independent import validate_hash
from .sapiens_v4_balanced import normalize
from .sapiens_v4_selection import validate_suite,grade
from .sapiens_v5_adaptive import exclusions
from .sapiens_v5_generalization import corrective_corpus
from .sapiens_v5_rate import RateController,CHECK_INTERVAL,MAX_STEPS

def rank(summary):
    return (-summary["critical_failures"],Fraction(summary["worst_stratum_language_rate"]),
            summary["complete_groups"],Fraction(summary["macro_rate"]),summary["correct"])

class Selection:
    """Protect every correct baseline AND selected-best development response."""
    def __init__(self,rows,commitment,baseline_sha256,final_prompts):
        validate_hash(baseline_sha256)
        if not isinstance(final_prompts,(set,frozenset)) or not final_prompts or any(not isinstance(p,str) or not p.strip() for p in final_prompts):
            raise ValueError("Reserved final prompts required")
        held=exclusions()|{normalize(r["prompt"]) for r in corrective_corpus()}|{normalize(p) for p in final_prompts}
        validate_suite(rows,commitment,held)
        self._rows=deepcopy(rows)
        self._commitment=commitment
        self._baseline_sha=baseline_sha256
        self._baseline=None
        self._best=None
        self._best_correct=None
        self._history=[]
        self._controller=RateController()
        self._final_restored=False

    def rate(self,step):
        if self._baseline is None:raise ValueError("Baseline not observed")
        return self._controller.rate(step)

    def observe(self,step,adapter_sha256,report,losses=None):
        if type(step) is not int or step!=len(self._history)*CHECK_INTERVAL or step>MAX_STEPS:
            raise ValueError("Unexpected checkpoint")
        if self._controller.manifest()["halted"]:raise ValueError("Selection halted")
        if digest(self._rows)!=self._commitment:raise ValueError("Development commitment changed")
        if step==0 and (adapter_sha256!=self._baseline_sha or losses is not None):raise ValueError("Wrong baseline")
        correct,summary=grade(self._rows,report,adapter_sha256,self._commitment)
        if step==0:
            self._baseline=correct.copy()
            baseline_lost=best_lost=critical_lost=0
            improved=True
            decision=None
        else:
            baseline_lost=sum(v and not correct[k] for k,v in self._baseline.items())
            best_lost=sum(v and not correct[k] for k,v in self._best_correct.items())
            critical_lost=sum(r["critical"] and self._best_correct[r["id"]] and not correct[r["id"]] for r in self._rows)
            improved=not (baseline_lost or best_lost or critical_lost) and rank(summary)>rank(self._best["summary"])
            if adapter_sha256==self._best["adapter_sha256"] and correct!=self._best_correct:
                raise ValueError("Inconsistent observations for identical selected adapter")
            if adapter_sha256==self._baseline_sha and correct!=self._baseline:
                raise ValueError("Inconsistent observations for identical baseline")
            # Best-case losses also trigger rollback even if baseline was preserved.
            decision=self._controller.observe(step,losses,baseline_lost,critical_lost,improved,best_losses=best_lost)
        entry={"step":step,"adapter_sha256":adapter_sha256,"summary":summary,
               "baseline_correct_losses":baseline_lost,"best_correct_losses":best_lost,
               "critical_regressions":critical_lost,"eligible":not (baseline_lost or best_lost or critical_lost),
               "selected":improved,"observations_sha256":digest(report),"rate_decision":decision}
        self._history.append(deepcopy(entry))
        if improved:
            self._best=deepcopy(entry)
            self._best_correct=correct.copy()
        return {**deepcopy(entry),"selected_step":self._best["step"],"selected_adapter_sha256":self._best["adapter_sha256"]}

    def acknowledge_restore(self,actual_sha256,optimizer_reset=False):
        if self._best is None:raise ValueError("Missing checkpoint")
        validate_hash(actual_sha256)
        expected=self._best["adapter_sha256"]
        if actual_sha256!=expected:raise ValueError("Restored adapter mismatch")
        if self._controller.manifest()["halted"]:
            self._final_restored=True
        else:self._controller.acknowledge_restore(actual_sha256,expected,optimizer_reset)
        return True

    def manifest(self):
        if self._best is None:raise ValueError("Missing baseline")
        rates=self._controller.manifest()
        return {"development_sha256":self._commitment,"baseline_adapter_sha256":self._baseline_sha,
                "selected_step":self._best["step"],"selected_adapter_sha256":self._best["adapter_sha256"],
                "history":deepcopy(self._history),"rate_controller":rates,
                "final_restore_acknowledged":self._final_restored,
                "selection_complete":rates["halted"] and self._final_restored,
                "baseline_retained":self._best["step"]==0,
                "selection_rule":"no_baseline_or_best_case_loss_then_critical_worst_groups_macro_total_earliest",
                "final_holdout_used_for_scoring":False,"training_performed_by_selector":False,
                "independent_validation":False,"automatic_promotion":False,"release_ready":False}
