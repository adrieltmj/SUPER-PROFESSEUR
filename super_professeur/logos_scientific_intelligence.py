"""Restricted scientific hypothesis checks; never certifies novel scientific knowledge."""
from dataclasses import dataclass
from fractions import Fraction
import hashlib
import json
import math

def rational(value):
    if type(value) not in (int,str) or len(str(value))>64:
        raise ValueError("bounded exact rational required")
    result=Fraction(value)
    if abs(result.numerator)>10**12 or result.denominator>10**12:
        raise ValueError("rational exceeds bound")
    return result

@dataclass(frozen=True)
class Hypothesis:
    title: str
    coefficients: tuple
    def __post_init__(self):
        if not isinstance(self.title,str) or not 1<=len(self.title.strip())<=300:
            raise ValueError("invalid hypothesis title")
        if not isinstance(self.coefficients,tuple) or not 1<=len(self.coefficients)<=9:
            raise ValueError("polynomial degree limit")
        for coefficient in self.coefficients:
            rational(coefficient)

def evaluate(hypothesis,x):
    x=rational(x)
    result=Fraction(0)
    for coefficient in reversed(hypothesis.coefficients):
        result=result*x+rational(coefficient)
    return result

def compare_polynomials(left,right,*,lower=-10,upper=10):
    if type(lower) is not int or type(upper) is not int or not -1000<=lower<=upper<=1000:
        raise ValueError("invalid search interval")
    a=list(map(rational,left.coefficients))
    b=list(map(rational,right.coefficients))
    n=max(len(a),len(b))
    identical=a+[Fraction(0)]*(n-len(a))==b+[Fraction(0)]*(n-len(b))
    counterexample=None
    if not identical:
        for x in range(lower,upper+1):
            y,z=evaluate(left,x),evaluate(right,x)
            if y!=z:
                counterexample={"x":x,"left":str(y),"right":str(z)}
                break
    return {"status":"polynomial_identity_proven" if identical else "polynomial_identity_disproved",
            "counterexample":counterexample,"method":"exact coefficient equality",
            "search_interval":[lower,upper],"general_scientific_claim_certified":False}

def compare_observations(hypothesis,observations):
    if not isinstance(observations,(list,tuple)) or not 1<=len(observations)<=1000:
        raise ValueError("invalid observations")
    rows=[]
    for observation in observations:
        x,y,tolerance=(rational(observation[k]) for k in ("x","y","tolerance"))
        if tolerance<0:
            raise ValueError("negative tolerance")
        predicted=evaluate(hypothesis,str(x))
        error=abs(predicted-y)
        rows.append({"x":str(x),"observed":str(y),"predicted":str(predicted),
                     "absolute_error":str(error),"tolerance":str(tolerance),"passed":error<=tolerance})
    return {"rows":rows,"passed":sum(r["passed"] for r in rows),"total":len(rows),
            "status":"consistent_with_supplied_observations" if all(r["passed"] for r in rows) else "inconsistent_with_supplied_observations",
            "measurement_provenance_verified":False,"causality_proven":False}

def simulate_decay(rate,initial,*,duration=1.0,steps=100):
    """Euler convergence check against analytic exponential decay, not a physical experiment."""
    if any(type(v) not in (int,float) or not math.isfinite(v) for v in (rate,initial,duration)):
        raise ValueError("nonfinite inputs")
    if not 0<=rate<=100 or not 0<=initial<=1e6 or not 0<duration<=100:
        raise ValueError("simulation bounds")
    if type(steps) is not int or not 2<=steps<=10000 or rate*duration/steps>1:
        raise ValueError("unstable or excessive step count")
    def run(n):
        y=float(initial)
        dt=duration/n
        for _ in range(n):
            y-=rate*y*dt
        return y
    exact=initial*math.exp(-rate*duration)
    coarse,fine=run(steps),run(2*steps)
    return {"method":"explicit Euler","coarse":coarse,"fine":fine,"analytic":exact,
            "coarse_error":abs(coarse-exact),"fine_error":abs(fine-exact),
            "convergence_observed":abs(fine-exact)<=abs(coarse-exact)+1e-12,
            "physical_validation":False}

def knowledge_record(hypothesis,checks):
    if not isinstance(checks,list) or not 1<=len(checks)<=20:
        raise ValueError("bounded check list required")
    payload={"title":hypothesis.title,"coefficients":[str(rational(c)) for c in hypothesis.coefficients],
             "checks":checks,"status":"quarantined_hypothesis",
             "independent_review_required":True,"teaching_as_fact_authorized":False}
    raw=json.dumps(payload,sort_keys=True,ensure_ascii=False,allow_nan=False,separators=(",",":"))
    if len(raw)>1000000:
        raise ValueError("record too large")
    return {**payload,"sha256":hashlib.sha256(raw.encode()).hexdigest()}
