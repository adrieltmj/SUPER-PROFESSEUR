"""Bounded model families, prospective experiment planning and exact relation search."""
from fractions import Fraction as F
from itertools import combinations
from .science import digest
from .genesis_discovery import points,number,fit,predict

FAMILIES=("constant","linear","quadratic","inverse","proportional")

def features(f,x):
    if f=="constant":return [F(1)]
    if f=="linear":return [F(1),x]
    if f=="quadratic":return [F(1),x,x*x]
    if f=="inverse":
        if not x:raise ValueError("Inverse model requires nonzero x")
        return [F(1),1/x]
    if f=="proportional":return [x]
    raise ValueError("Unknown hypothesis family")

def evaluate(f,c,x):
    return sum((a*b for a,b in zip(c,features(f,x))),F(0))

def estimate(f,rows):
    if f in ("constant","linear","quadratic"):return fit(rows,("constant","linear","quadratic").index(f))
    if f=="inverse":return fit([(1/x,y) for x,y in rows],1)
    denominator=sum(x*x for x,y in rows)
    if not denominator:raise ValueError("Singular fit")
    c=[sum(x*y for x,y in rows)/denominator]
    if sum(x*(y-c[0]*x) for x,y in rows):raise RuntimeError("Normal equation failed")
    return c

def hypotheses(training,validation,families=None,tolerance="0"):
    train,test=points(training,3),points(validation,2)
    if {x for x,y in train}&{x for x,y in test}:raise ValueError("Disjoint x values required")
    families=list(FAMILIES) if families is None else families
    if not isinstance(families,list) or not 2<=len(families)<=5 or any(not isinstance(f,str) or f not in FAMILIES for f in families) or len(set(families))!=len(families):
        raise ValueError("Two to five distinct supported families required")
    tol=number(tolerance)
    if tol<0:raise ValueError("Nonnegative tolerance required")
    results=[];excluded=[]
    for f in families:
        if f=="inverse" and any(not x for x,y in train+test):
            excluded.append({"family":f,"reason":"zero_in_domain"});continue
        c=estimate(f,train)
        for j in range(len(c)):
            if sum((y-evaluate(f,c,x))*features(f,x)[j] for x,y in train):
                raise RuntimeError("Residual orthogonality failed")
        errors=[y-evaluate(f,c,x) for x,y in test]
        results.append({"family":f,"coefficients":list(map(str,c)),
                        "validation_mse":str(sum(e*e for e in errors)/len(errors)),
                        "within_declared_tolerance":all(abs(e)<=tol for e in errors),
                        "normal_equations_verified":True})
    results.sort(key=lambda r:(F(r["validation_mse"]),len(r["coefficients"]),r["family"]))
    data={"families":results,"excluded":excluded,"preferred_candidate":results[0]["family"] if results else None,
          "training":[{"x":str(x),"y":str(y)} for x,y in train],
          "validation":[{"x":str(x),"y":str(y)} for x,y in test],"tolerance":str(tol),
          "selection_uses_validation":True,"independent_test_performed":False,"scientific_claim_verified":False}
    return data|{"report_sha256":digest(data)}

def experiments(training,validation,candidates,tolerance="0",limit=5):
    if not isinstance(candidates,list) or not 1<=len(candidates)<=32 or type(limit) is not int or not 1<=limit<=5:
        raise ValueError("Invalid experiment bounds")
    report=hypotheses(training,validation,tolerance=tolerance)
    seen={F(r["x"]) for r in report["training"]+report["validation"]}
    grid=list(map(number,candidates))
    if len(set(grid))!=len(grid) or set(grid)&seen:raise ValueError("Unique unmeasured points required")
    lo=min(F(r["x"]) for r in report["training"]);hi=max(F(r["x"]) for r in report["training"])
    if any(not lo<=x<=hi for x in grid):raise ValueError("Candidate outside training range")
    models=[(r["family"],list(map(F,r["coefficients"]))) for r in report["families"] if r["within_declared_tolerance"]]
    tol=number(tolerance);rows=[]
    for x in grid:
        if len(models)<2 or (not x and any(f=="inverse" for f,c in models)):continue
        values={f:evaluate(f,c,x) for f,c in models}
        pairs=sum(abs(a-b)>2*tol for a,b in combinations(values.values(),2))
        if not pairs:continue
        rows.append({"x":str(x),"predictions":{k:str(v) for k,v in values.items()},
                     "distinguishable_pairs":pairs,"spread":str(max(values.values())-min(values.values())),
                     "status":"unmeasured_candidate"})
    rows.sort(key=lambda r:(-r["distinguishable_pairs"],-F(r["spread"]),F(r["x"])))
    data={"model_report_sha256":report["report_sha256"],"proposed_measurements":rows[:limit],
          "candidate_models":[f for f,c in models],"measurement_executed":False,
          "physical_protocol_validated":False,"scientific_claim_verified":False}
    return data|{"report_sha256":digest(data)}

def relation(sequence,check):
    if not isinstance(sequence,list) or not 4<=len(sequence)<=24 or not isinstance(check,list) or not 2<=len(check)<=8:
        raise ValueError("Expected 4–24 fitting terms and 2–8 verification terms")
    values=list(map(number,sequence));held=list(map(number,check))
    d=[b-a for a,b in zip(values,values[1:])]
    options=[]
    if len(set(d))==1:options.append(("arithmetic",lambda n:values[0]+n*d[0],{"difference":str(d[0])}))
    if all(values[:-1]):
        ratios=[b/a for a,b in zip(values,values[1:])]
        if len(set(ratios))==1 and abs(ratios[0])<=10:options.append(("geometric",lambda n:values[0]*ratios[0]**n,{"ratio":str(ratios[0])}))
    dd=[b-a for a,b in zip(d,d[1:])]
    if len(set(dd))==1:options.append(("quadratic_difference",lambda n:values[0]+n*d[0]+F(n*(n-1),2)*dd[0],{"first_difference":str(d[0]),"second_difference":str(dd[0])}))
    out=[]
    for name,p,params in options:
        if [p(n) for n in range(len(values))]!=values:raise RuntimeError("Relation fit failed")
        prediction=[p(n) for n in range(len(values),len(values)+len(held))]
        out.append({"family":name,"parameters":params,"predictions":list(map(str,prediction)),
                    "heldout_matches":prediction==held})
    data={"candidates":out,"scope":"finite_sequence_pattern_search","unique_general_law_proved":False,"scientific_claim_verified":False}
    return data|{"report_sha256":digest(data)}
