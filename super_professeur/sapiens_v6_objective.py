"""V6 stage 02: bounded, example-normalized objective; no optimizer or model calls."""
from fractions import Fraction
from math import isfinite
from .sapiens_method_learning import mean_logprob

# Two predeclared experimental arms. Neither has demonstrated superiority.
ARMS={"supervised":0.0,"contrastive":0.1}
ANCHORS=frozenset(("v1","v2","v3","direct_v3"))

def plan(batch,arm):
    """Assign equal total weight to rehearsal and corrective examples."""
    if not isinstance(arm,str) or arm not in ARMS:raise ValueError("Unknown objective arm")
    if not isinstance(batch,(tuple,list)) or len(batch)!=4:raise ValueError("Expected four examples")
    sources=[];keys=set()
    for row in batch:
        if not isinstance(row,dict) or row.get("source") not in ANCHORS|{"corrective"} or not isinstance(row.get("id"),str) or not row["id"]:
            raise ValueError("Invalid training exposure")
        key=(row["source"],row["id"])
        if key in keys:raise ValueError("Duplicate training exposure")
        keys.add(key);sources.append(row["source"])
    n=sources.count("corrective")
    if n!=2:raise ValueError("Expected two corrective and two rehearsal examples")
    weights=tuple(Fraction(1,2*n) if s=="corrective" else Fraction(1,2*(len(sources)-n)) for s in sources)
    return weights,ARMS[arm]

def validate_pairs(indices,arm):
    if not isinstance(arm,str) or arm not in ARMS:raise ValueError("Unknown objective arm")
    if not isinstance(indices,(tuple,list)) or any(type(i) is not int or not 0<=i<4 for i in indices) or len(set(indices))!=len(indices):
        raise ValueError("Invalid contrastive indices")
    if indices and arm=="supervised":raise ValueError("Supervised arm must not use rejected targets")
    return tuple(indices)

def scalar_objective(batch,arm,positive_nll,pairs=()):
    """Reference calculation for auditing per-example NLL and pair penalties."""
    weights,coefficient=plan(batch,arm)
    if not isinstance(positive_nll,(tuple,list)) or len(positive_nll)!=4:raise ValueError("Invalid positive losses")
    def finite_nonnegative(v):
        return type(v) in (int,float) and isfinite(v) and v>=0
    if not all(finite_nonnegative(v) for v in positive_nll):raise ValueError("Invalid positive losses")
    if not isinstance(pairs,(tuple,list)) or any(not isinstance(p,(tuple,list)) or len(p)!=2 for p in pairs):raise ValueError("Invalid pair penalties")
    validate_pairs([p[0] for p in pairs],arm)
    if not all(finite_nonnegative(p[1]) for p in pairs):raise ValueError("Invalid pair penalties")
    supervised=sum(float(w)*v for w,v in zip(weights,positive_nll))
    contrastive=sum(float(weights[i])*v for i,v in pairs)
    total=supervised+coefficient*contrastive
    if not all(isfinite(v) for v in (supervised,contrastive,total)):raise ValueError("Nonfinite objective")
    return {"supervised":supervised,"contrastive":contrastive,"total":total,"pair_count":len(pairs),"arm":arm}

def objective(torch,batch,arm,positive_logits,positive_labels,*,indices=(),negative_logits=None,negative_labels=None):
    """Differentiable equivalent. Each example is length-normalized incl. EOS.
    The pair term is weighted over all examples, not just the rejected subset.
    Caller must validate canonical training provenance and rejected target validity.
    """
    weights,coefficient=plan(batch,arm);indices=validate_pairs(indices,arm)
    if positive_logits.ndim!=3 or positive_labels.ndim!=2 or positive_logits.shape[:2]!=positive_labels.shape or positive_labels.shape[0]!=4 or positive_labels.shape[1]<2 or not bool(positive_labels[:,0].eq(-100).all()):
        raise ValueError("Invalid positive tensor dimensions or prompt masking")
    positives=mean_logprob(torch,positive_logits,positive_labels)
    w=positives.new_tensor([float(v) for v in weights])
    if not bool(torch.isfinite(positives).all()) or bool(positives.gt(0).any()):raise ValueError("Invalid positive scores")
    supervised=-(w*positives).sum()
    contrastive=supervised.new_zeros(())
    if indices:
        if negative_logits is None or negative_labels is None or negative_logits.ndim!=3 or negative_labels.ndim!=2 or negative_logits.shape[:2]!=negative_labels.shape or negative_labels.shape[0]!=len(indices) or negative_labels.shape[1]<2 or not bool(negative_labels[:,0].eq(-100).all()):
            raise ValueError("Invalid negative tensor dimensions or prompt masking")
        if negative_logits.shape[-1]!=positive_logits.shape[-1]:raise ValueError("Vocabulary mismatch")
        negatives=mean_logprob(torch,negative_logits,negative_labels)
        if not bool(torch.isfinite(negatives).all()) or bool(negatives.gt(0).any()):raise ValueError("Invalid negative scores")
        idx=torch.tensor(indices,device=positives.device,dtype=torch.long)
        penalties=torch.nn.functional.softplus(0.2-(positives[idx]-negatives))
        contrastive=(w[idx]*penalties).sum()
    elif negative_logits is not None or negative_labels is not None:raise ValueError("Unexpected negative tensors")
    total=supervised+coefficient*contrastive
    if not bool(torch.isfinite(total)):raise ValueError("Nonfinite objective")
    return total,{"supervised":supervised,"contrastive":contrastive,"pair_count":len(indices),"arm":arm}
