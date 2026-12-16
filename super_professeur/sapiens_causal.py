"""Exact finite structural causal models. Assumptions are supplied, not discovered."""
from copy import deepcopy
from fractions import Fraction
from itertools import product
import re
from .math_tools import rational

class CausalError(ValueError):
    pass

def name_ok(x):
    return isinstance(x,str) and bool(re.fullmatch(r"[A-Za-z][A-Za-z0-9_]{0,15}",x))

class CausalModel:
    def __init__(self,noise,equations):
        if not isinstance(noise,dict) or not 1<=len(noise)<=8 or not isinstance(equations,dict) or not 1<=len(equations)<=12:
            raise CausalError("Model requires 1-8 independent noise variables and 1-12 equations")
        if not all(name_ok(k) for k in [*noise,*equations]) or set(noise)&set(equations):
            raise CausalError("Invalid or overlapping variable names")
        self.noise={k:rational(v) for k,v in noise.items()}
        if any(not 0<=v<=1 for v in self.noise.values()):raise CausalError("Probabilities must be between zero and one")
        dependencies={}
        nodes=0
        def validate(expr,depth=0):
            nonlocal nodes
            nodes+=1
            if nodes>256 or depth>12:raise CausalError("Expression exceeds bounds")
            if type(expr) is bool:return set()
            if isinstance(expr,str):
                if expr not in noise and expr not in equations:raise CausalError("Unknown variable")
                return {expr} if expr in equations else set()
            if not isinstance(expr,list) or not expr or expr[0] not in ("not","and","or","xor") or len(expr)!=(2 if expr[0]=="not" else 3):
                raise CausalError("Invalid Boolean expression")
            result=set()
            for child in expr[1:]:result|=validate(child,depth+1)
            return result
        for key,expr in equations.items():dependencies[key]=validate(expr)
        self.order=[];active=set();done=set()
        def visit(key):
            if key in active:raise CausalError("Cyclic structural model")
            if key in done:return
            active.add(key)
            for dep in sorted(dependencies[key]):visit(dep)
            active.remove(key);done.add(key);self.order.append(key)
        for key in equations:visit(key)
        self.equations=deepcopy(equations)

    def assignment(self,values):
        if not isinstance(values,dict) or any(k not in self.equations or type(v) is not bool for k,v in values.items()):
            raise CausalError("Assignments require known endogenous variables and Boolean values")

    def worlds(self):
        for values in product((False,True),repeat=len(self.noise)):
            env=dict(zip(self.noise,values));weight=Fraction(1)
            for key,p in self.noise.items():weight*=p if env[key] else 1-p
            if weight:yield env,weight

    def resolve(self,world,interventions):
        env=dict(world)
        def val(expr):
            if type(expr) is bool:return expr
            if isinstance(expr,str):return env[expr]
            op,*args=expr;a=val(args[0])
            if op=="not":return not a
            b=val(args[1])
            return {"and":a and b,"or":a or b,"xor":a!=b}[op]
        for key in self.order:
            env[key]=interventions[key] if key in interventions else val(self.equations[key])
        return env

    def query(self,outcome,observe=None,intervene=None,mode="interventional"):
        observe={} if observe is None else observe
        intervene={} if intervene is None else intervene
        if not name_ok(outcome) or outcome not in self.equations or mode not in ("interventional","counterfactual"):
            raise CausalError("Unknown outcome or mode")
        self.assignment(observe);self.assignment(intervene)
        total=Fraction(0);positive=Fraction(0);worlds=0
        for world,weight in self.worlds():
            altered=self.resolve(world,intervene)
            evidence=self.resolve(world,{}) if mode=="counterfactual" else altered
            if any(evidence[k]!=v for k,v in observe.items()):continue
            worlds+=1;total+=weight
            if altered[outcome]:positive+=weight
        return {"status":"computed" if total else "impossible_evidence",
                "probability":str(positive/total) if total else None,"evidence_probability":str(total),
                "worlds_matched":worlds,"mode":mode,"scope":"supplied_finite_boolean_structural_model",
                "empirical_causality_verified":False,"assumptions":["Independent Bernoulli noise","Acyclic deterministic Boolean equations","Interventions replace structural equations","Counterfactual evidence uses the factual world"]}

def compare(noise,equations,outcome,treatment):
    model=CausalModel(noise,equations)
    if not name_ok(outcome) or not name_ok(treatment) or outcome==treatment:
        raise CausalError("Valid distinct treatment and outcome required")
    observed=model.query(outcome,{treatment:True})
    observed_control=model.query(outcome,{treatment:False})
    treated=model.query(outcome,intervene={treatment:True})
    control=model.query(outcome,intervene={treatment:False})
    effect=Fraction(treated["probability"])-Fraction(control["probability"])
    association=None
    if observed["probability"] is not None and observed_control["probability"] is not None:
        association=str(Fraction(observed["probability"])-Fraction(observed_control["probability"]))
    return {"observed_treated":observed,"observed_control":observed_control,
            "intervention_treated":treated,"intervention_control":control,
            "observational_difference":association,"average_causal_effect":str(effect),
            "empirical_causality_verified":False}


def compare_hypotheses(hypotheses,outcome,treatment):
    """Compare models observationally and experimentally without selecting a truth."""
    if not isinstance(hypotheses,list) or not 2<=len(hypotheses)<=4:
        raise CausalError("Provide two to four competing hypotheses")
    rows=[];seen=set()
    for h in hypotheses:
        if not isinstance(h,dict) or set(h)!={"name","noise","equations"} or not name_ok(h["name"]) or h["name"] in seen:
            raise CausalError("Invalid or duplicate hypothesis")
        seen.add(h["name"])
        m=CausalModel(h["noise"],h["equations"])
        if not name_ok(outcome) or not name_ok(treatment) or outcome==treatment or outcome not in m.equations or treatment not in m.equations:
            raise CausalError("Distinct treatment and outcome required in every hypothesis")
        joint={f"{int(x)}{int(y)}":Fraction(0) for x,y in product((False,True),repeat=2)}
        for world,w in m.worlds():
            env=m.resolve(world,{})
            joint[f"{int(env[treatment])}{int(env[outcome])}"]+=w
        interventions={str(int(v)):m.query(outcome,intervene={treatment:v})["probability"] for v in (False,True)}
        rows.append({"name":h["name"],"observational_joint":{k:str(v) for k,v in joint.items()},
                     "interventional_outcome":interventions,
                     "average_causal_effect":str(Fraction(interventions["1"])-Fraction(interventions["0"]))})
    pairs=[]
    for i,left in enumerate(rows):
        for right in rows[i+1:]:
            observational=left["observational_joint"]==right["observational_joint"]
            distinguishes=[k for k in ("0","1") if left["interventional_outcome"][k]!=right["interventional_outcome"][k]]
            pairs.append({"models":[left["name"],right["name"]],"same_observed_pair_distribution":observational,
                          "distinguishing_interventions":[{treatment:bool(int(k))} for k in distinguishes]})
    return {"hypotheses":rows,"comparisons":pairs,"selected_hypothesis":None,
            "scope":"predictions of supplied models for treatment and outcome only",
            "empirical_causality_verified":False}
