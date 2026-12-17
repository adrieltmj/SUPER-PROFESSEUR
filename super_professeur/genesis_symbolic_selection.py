"""Bounded symbolic candidate selection, not a novelty or causality certificate."""
import math
import itertools

def _data(rows):
    if not isinstance(rows,list) or not 8<=len(rows)<=500:
        raise ValueError("expected 8 to 500 observations")
    out=[]
    for row in rows:
        if not isinstance(row,list) or len(row)!=2 or any(type(v) not in (int,float) or not math.isfinite(v) or abs(v)>1000 for v in row):
            raise ValueError("invalid observation")
        out.append(tuple(map(float,row)))
    if len({x for x,y in out})!=len(out):
        raise ValueError("duplicate coordinates")
    return out

def fit_candidates(training,validation,*,tolerance=0.01):
    import numpy as np
    if type(tolerance) not in (float,int) or not math.isfinite(tolerance) or not 0<tolerance<=100:
        raise ValueError("invalid tolerance")
    parts=[_data(p) for p in (training,validation)]
    coords=[{x for x,y in p} for p in parts]
    if any(a&b for a,b in itertools.combinations(coords,2)):
        raise ValueError("overlapping partitions")
    def design(x,terms):
        return np.column_stack([np.ones_like(x) if t=="1" else x if t=="x" else x*x if t=="x^2" else x*x*x if t=="x^3" else np.sin(x) if t=="sin(x)" else np.cos(x) for t in terms])
    candidates=[("1",),("1","x"),("1","x","x^2"),("1","x","x^2","x^3"),("1","sin(x)"),("1","cos(x)"),("1","sin(x)","cos(x)")]
    x,y=np.array(parts[0]).T
    vx,vy=np.array(parts[1]).T
    results=[]
    for terms in candidates:
        matrix=design(x,terms)
        if np.linalg.cond(matrix)>1e10:
            continue
        coeff=np.linalg.lstsq(matrix,y,rcond=None)[0]
        errors=np.abs(design(vx,terms)@coeff-vy)
        results.append({"terms":list(terms),"coefficients":coeff.tolist(),"validation_mae":float(errors.mean()),"validation_max_error":float(errors.max()),"complexity":len(terms)})
    if not results:
        raise ValueError("no numerically stable candidates")
    eligible=[r for r in results if r["validation_max_error"]<=tolerance]
    report={"candidates":results,"selected":None,"counterexamples":[],"status":"no_candidate","novelty_verified":False,"independent_review_required":True}
    if not eligible:
        return report
    best=min(eligible,key=lambda r:(r["complexity"],r["validation_mae"]))
    report.update(selected=best,status="selected_before_challenge")
    return report

def select_models(training,validation,challenge,*,tolerance=0.01):
    report=fit_candidates(training,validation,tolerance=tolerance)
    held=_data(challenge)
    observed={float(x) for x,y in training+validation}
    if any(x in observed for x,y in held):
        raise ValueError("overlapping partitions")
    if report["selected"] is None:
        return report
    best=report["selected"]
    predictions=[predict(best,x) for x,y in held]
    report["counterexamples"]=[{"x":x,"observed":y,"predicted":p}
                               for (x,y),p in zip(held,predictions) if abs(p-y)>tolerance]
    report["status"]="refuted_on_challenge" if report["counterexamples"] else "consistent_on_supplied_challenge"
    return report

def predict(model,x):
    basis={"1":1.0,"x":x,"x^2":x*x,"x^3":x*x*x,"sin(x)":math.sin(x),"cos(x)":math.cos(x)}
    return math.fsum(c*basis[t] for t,c in zip(model["terms"],model["coefficients"],strict=True))
