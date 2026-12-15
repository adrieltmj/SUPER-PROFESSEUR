"""Paired potential outcomes under an explicitly supplied Boolean causal model."""
from fractions import Fraction as F
from .sapiens_causal import CausalModel
from .science import digest

def analyze(noise,equations,outcome,treatment,observe=None):
    model=CausalModel(noise,equations)
    if not isinstance(outcome,str) or not isinstance(treatment,str) or outcome==treatment or outcome not in model.equations or treatment not in model.equations:
        raise ValueError("Distinct known treatment and outcome required")
    observed={} if observe is None else observe
    model.assignment(observed)
    total=F(0);pairs={"00":F(0),"01":F(0),"10":F(0),"11":F(0)}
    for world,w in model.worlds():
        factual=model.resolve(world,{})
        if any(factual[k]!=v for k,v in observed.items()):continue
        left=model.resolve(world,{treatment:False})[outcome]
        right=model.resolve(world,{treatment:True})[outcome]
        pairs[f"{int(left)}{int(right)}"]+=w;total+=w
    if not total:
        data={"status":"impossible_evidence","evidence_probability":"0","joint":None,"average_effect":None}
    else:
        normalized={k:v/total for k,v in pairs.items()}
        effect=normalized["01"]-normalized["10"]
        left=model.query(outcome,observed,{treatment:False},"counterfactual")
        right=model.query(outcome,observed,{treatment:True},"counterfactual")
        if effect!=F(right["probability"])-F(left["probability"]):raise RuntimeError("Counterfactual marginal check failed")
        data={"status":"computed","evidence_probability":str(total),"joint":{k:str(v) for k,v in normalized.items()},
              "average_effect":str(effect),"probability_benefit":str(normalized["01"]),"probability_harm":str(normalized["10"]),
              "marginal_cross_check_passed":True}
    data.update(scope="supplied_boolean_model_same_noise_counterfactual",empirical_causality_verified=False)
    return data|{"report_sha256":digest(data)}
