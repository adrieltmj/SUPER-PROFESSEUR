"""Optional PySR laboratory. Run only in an operator-controlled Julia environment."""
import math
from itertools import combinations

def _partition(rows):
    if not isinstance(rows,list) or not 12<=len(rows)<=300:
        raise ValueError("expected 12 to 300 observations")
    out=[]
    for r in rows:
        if not isinstance(r,list) or len(r)!=2 or any(type(v) not in (int,float) or not math.isfinite(v) or abs(v)>100 for v in r):
            raise ValueError("invalid observation")
        out.append(tuple(map(float,r)))
    if len({x for x,y in out})!=len(out):
        raise ValueError("duplicate coordinates")
    return out

def discover_symbolic(training,validation,challenge,*,allow_julia=False,iterations=20,tolerance=0.05):
    if allow_julia is not True:
        raise PermissionError("operator approval for Julia initialization required")
    if type(iterations) is not int or not 1<=iterations<=40:
        raise ValueError("invalid iteration budget")
    if type(tolerance) not in (int,float) or not math.isfinite(tolerance) or not 0<tolerance<=10:
        raise ValueError("invalid tolerance")
    parts=[_partition(p) for p in (training,validation,challenge)]
    sets=[{x for x,y in p} for p in parts]
    if any(a&b for a,b in combinations(sets,2)):
        raise ValueError("overlapping partitions")
    import numpy as np
    import tempfile
    from pysr import PySRRegressor
    x,y=np.array(parts[0]).T
    vx,vy=np.array(parts[1]).T
    cx,cy=np.array(parts[2]).T
    with tempfile.TemporaryDirectory(prefix="sp-symbolic-") as tmp:
        model=PySRRegressor(niterations=iterations,populations=4,population_size=20,
            maxsize=15,binary_operators=["+","-","*"],unary_operators=["sin","cos"],
            parallelism="serial",random_state=42,deterministic=True,
            timeout_in_seconds=90,verbosity=0,progress=False,output_directory=tmp)
        model.fit(x.reshape(-1,1),y)
        candidates=[]
        for index,row in model.equations_.iterrows():
            pred=np.asarray(model.predict(vx.reshape(-1,1),index=index),dtype=float).reshape(-1)
            if pred.shape!=vy.shape or not np.isfinite(pred).all():
                continue
            error=np.abs(pred-vy)
            candidates.append({"index":int(index),"expression":str(row["equation"]),
                "complexity":int(row["complexity"]),"validation_mae":float(error.mean()),
                "validation_max_error":float(error.max())})
        eligible=[c for c in candidates if c["validation_max_error"]<=tolerance]
        result={"candidates":candidates,"selected":None,"counterexamples":[],
                "status":"no_candidate","novelty_verified":False,
                "dimensional_consistency_verified":False,"independent_review_required":True}
        if not eligible:
            return result
        chosen=min(eligible,key=lambda c:(c["complexity"],c["validation_mae"]))
        pred=np.asarray(model.predict(cx.reshape(-1,1),index=chosen["index"]),dtype=float).reshape(-1)
        result["selected"]=chosen
        if pred.shape!=cy.shape or not np.isfinite(pred).all():
            result["status"]="invalid_challenge_predictions"
            return result
        result["counterexamples"]=[{"x":float(a),"observed":float(b),"predicted":float(c)}
            for a,b,c in zip(cx,cy,pred) if abs(b-c)>tolerance]
        result["status"]="refuted_on_challenge" if result["counterexamples"] else "consistent_on_supplied_challenge"
        return result
