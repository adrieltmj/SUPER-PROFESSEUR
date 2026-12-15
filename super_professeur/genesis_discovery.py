"""Exact bounded polynomial hypothesis exploration, not empirical discovery."""
from fractions import Fraction as F
from .math_tools import rational
from .science import digest

VERSION="genesis-polynomial-v1"
DEGREES=(0,1,2)

def number(value):
    n=rational(value)
    if abs(n)>10000 or n.denominator>10000:
        raise ValueError("Observation exceeds numerical bounds")
    return n

def points(rows,minimum):
    if not isinstance(rows,list) or not minimum<=len(rows)<=32:
        raise ValueError("Invalid observation count")
    out=[]
    for row in rows:
        if not isinstance(row,dict) or set(row)!={"x","y"}:
            raise ValueError("Observations require x and y")
        out.append((number(row["x"]),number(row["y"])))
    if len({x for x,y in out})!=len(out):
        raise ValueError("Distinct x values required within each split")
    return sorted(out)

def predict(coefs,x):
    y=F(0)
    for c in reversed(coefs):
        y=y*x+c
    return y

def fit(rows,degree):
    # Exact normal equations for unweighted least squares.
    n=degree+1
    matrix=[[sum(x**(i+j) for x,y in rows) for j in range(n)]+[sum(y*x**i for x,y in rows)] for i in range(n)]
    matrix=[[F(v) for v in row] for row in matrix]
    for i in range(n):
        p=next((p for p in range(i,n) if matrix[p][i]),None)
        if p is None:
            raise ValueError("Singular hypothesis fit")
        matrix[i],matrix[p]=matrix[p],matrix[i]
        pivot=matrix[i][i]
        matrix[i]=[v/pivot for v in matrix[i]]
        for j in range(n):
            if i!=j:
                factor=matrix[j][i]
                matrix[j]=[u-factor*v for u,v in zip(matrix[j],matrix[i])]
    coefs=[row[-1] for row in matrix]
    # Residual orthogonality independently checks the least-squares solution.
    if any(sum((y-predict(coefs,x))*x**i for x,y in rows)!=0 for i in range(n)):
        raise RuntimeError("Fit verification failed")
    return coefs

def mse(rows,coefs):
    return sum((y-predict(coefs,x))**2 for x,y in rows)/len(rows)

def explore(training,validation,tolerance="0"):
    train=points(training,3)
    test=points(validation,2)
    seen={x for x,y in train+test}
    if len(seen)!=len(train)+len(test):
        raise ValueError("Training and validation x values must be disjoint")
    tol=number(tolerance)
    if tol<0:
        raise ValueError("Tolerance must be nonnegative")
    candidates=[]
    models={}
    for d in DEGREES:
        c=fit(train,d)
        models[d]=c
        residuals=[{"x":str(x),"observed":str(y),"predicted":str(predict(c,x)),
                    "residual":str(y-predict(c,x)),"exceeds_tolerance":abs(y-predict(c,x))>tol} for x,y in test]
        candidates.append({"degree":d,"coefficients":[str(v) for v in c],
                           "train_mse":str(mse(train,c)),"validation_mse":str(mse(test,c)),
                           "residuals":residuals,"fit_normal_equations_checked":True})
    best=min(F(r["validation_mse"]) for r in candidates)
    winners=[r["degree"] for r in candidates if F(r["validation_mse"])==best]
    # Grid of unobserved in-range x points only. No physical protocol inferred.
    lo,hi=train[0][0],train[-1][0]
    experiments=[]
    for i in range(1,32):
        x=lo+(hi-lo)*F(i,32)
        if x in seen:continue
        predictions={str(d):predict(models[d],x) for d in DEGREES}
        gap=max(predictions.values())-min(predictions.values())
        if gap>2*tol:
            experiments.append((gap,x,predictions))
    experiments.sort(key=lambda r:(-r[0],r[1]))
    proposed=[{"x":str(x),"predictions":{k:str(v) for k,v in p.items()},
               "prediction_spread":str(gap),"status":"unmeasured_candidate"} for gap,x,p in experiments[:5]]
    data={"version":VERSION,"training":[{"x":str(x),"y":str(y)} for x,y in train],
          "validation":[{"x":str(x),"y":str(y)} for x,y in test],"tolerance":str(tol)}
    result={"method":VERSION,"input":data,"input_sha256":digest(data),"hypotheses":candidates,
            "lowest_validation_error_degrees":winners,"preferred_candidate_degree":min(winners),
            "tie_break":"lowest_degree","proposed_measurements":proposed,
            "scope":"univariate_polynomial_model_comparison",
            "validation_used_for_model_selection":True,"independent_test_performed":False,
            "empirical_causality_verified":False,"scientific_claim_verified":False,
            "eligible_for_teaching_as_fact":False}
    return {**result,"report_sha256":digest(result)}

def reproduce(report):
    if not isinstance(report,dict) or not isinstance(report.get("input"),dict):
        raise ValueError("Invalid report")
    data=report["input"]
    expected=explore(data["training"],data["validation"],data["tolerance"])
    return {"matches":report==expected,"report_sha256":expected["report_sha256"],
            "scope":"same_implementation_reexecution","independent_replication":False,
            "scientific_claim_verified":False}
