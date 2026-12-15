"""Optional supervised + pairwise ranking objective for canonical V3 methods."""
import math
from .sapiens_curriculum_v3 import generate,validate
from .sapiens_indexed import inspect

def prepare_pairs(rows):
    # Use canonical training only; never let a held-out question enter this path.
    splits=generate()
    validate(splits)
    if rows!=splits["train"]:raise ValueError("Method learning requires canonical V3 training rows")
    result=[]
    for row in rows:
        good=inspect(row["chosen"],row["question"])
        bad=inspect(row["rejected"],row["question"])
        if good["status"]!="candidate" or bad["status"]!="candidate" or good["answer"]!=row["expected"] or bad["answer"]==good["answer"]:
            raise ValueError("Invalid contrastive pair")
        result.append({**row,"chosen":row["rejected"]})
    return result

def validate_weight(weight):
    if type(weight) not in (int,float) or not math.isfinite(weight) or not 0<=weight<=1:
        raise ValueError("Method weight must be finite and within [0,1]")
    return float(weight)

def mean_logprob(torch,logits,labels):
    """Length-normalized conditional log probability of completion incl. EOS."""
    shifted=labels[:,1:].contiguous()
    active=shifted.ne(-100)
    if not bool(active.any(dim=1).all()):raise ValueError("Missing completion labels")
    # Cross entropy avoids materializing a separate full log-softmax tensor.
    nll=torch.nn.functional.cross_entropy(logits[:,:-1,:].transpose(1,2).float(),
                                          shifted,reduction="none",ignore_index=-100)
    return -(nll*active).sum(dim=1)/active.sum(dim=1)

def ranking_loss(torch,positive,negative):
    if positive.shape!=negative.shape or positive.ndim!=1 or positive.numel()==0:
        raise ValueError("Invalid paired scores")
    # Experimental margin in mean log-probability units, not a calibrated probability.
    return torch.nn.functional.softplus(0.2-(positive-negative)).mean()

def objective(torch,chosen,rejected,chosen_labels,rejected_labels,weight):
    weight=validate_weight(weight)
    positive=mean_logprob(torch,chosen.logits,chosen_labels)
    negative=mean_logprob(torch,rejected.logits,rejected_labels)
    rank=ranking_loss(torch,positive,negative)
    return chosen.loss+weight*rank,rank

def train_methods(cpu,weight=0.25,*,curriculum_schedule=False,early_stop=False):
    """Explicit experimental entry point; no download, launch or promotion here."""
    from .sapiens_training import train
    weight=validate_weight(weight)
    if weight==0:raise ValueError("Use the ordinary trainer for zero method weight")
    return train(cpu,generate()["train"],method_weight=weight,curriculum_schedule=curriculum_schedule,early_stop=early_stop)
