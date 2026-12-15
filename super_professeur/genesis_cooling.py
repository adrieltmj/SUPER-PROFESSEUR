"""Competing discrete cooling models and finite experimental design."""
from fractions import Fraction as F
from itertools import combinations
from .genesis_discovery import number
from .science import digest

def compare(training,validation,ambient,rates,candidates,tolerance="0"):
    def read(rows,minimum):
        if not isinstance(rows,list) or not minimum<=len(rows)<=16:raise ValueError("Invalid observation count")
        out={}
        for r in rows:
            if not isinstance(r,dict) or set(r)!={"step","temperature"} or type(r["step"]) is not int or not 0<=r["step"]<=32 or r["step"] in out:
                raise ValueError("Unique integer measurement steps 0–32 required")
            out[r["step"]]=number(r["temperature"])
        return out
    train,held=read(training,3),read(validation,2)
    if 0 not in train or set(train)&set(held):raise ValueError("Initial temperature and disjoint validation required")
    env=number(ambient);initial=train[0]-env
    if initial<=0 or any(y<env for y in list(train.values())+list(held.values())):raise ValueError("Cooling from above constant ambient only")
    if not isinstance(rates,list) or not 1<=len(rates)<=24 or not isinstance(candidates,list) or not 1<=len(candidates)<=16:
        raise ValueError("Invalid finite parameter or experiment grid")
    grid=sorted(map(number,rates));tol=number(tolerance)
    if len(set(grid))!=len(grid) or any(not 0<r<1 for r in grid) or tol<0:
        raise ValueError("Unique rates strictly between 0 and 1, nonnegative tolerance")
    if any(type(t) is not int or not 1<=t<=32 for t in candidates) or len(set(candidates))!=len(candidates) or set(candidates)&(set(train)|set(held)):
        raise ValueError("Unique unmeasured candidate steps required")
    def pred(f,r,t):
        if f=="exponential_discrete":return env+initial*(1-r)**t
        if f=="linear_clipped":return env+initial*max(F(0),1-r*t)
        return env+initial/(1+r*t)
    def mse(f,r,rows):return sum((pred(f,r,t)-y)**2 for t,y in rows.items())/len(rows)
    models=[];eligible=[]
    for f in ("exponential_discrete","linear_clipped","reciprocal"):
        r=min(grid,key=lambda r:(mse(f,r,train),r))
        residuals=[pred(f,r,t)-y for t,y in sorted(held.items())]
        ok=all(abs(e)<=tol for e in residuals)
        if ok:eligible.append((f,r))
        models.append({"family":f,"rate":str(r),"training_mse":str(mse(f,r,train)),
                       "validation_mse":str(mse(f,r,held)),"within_tolerance":ok,
                       "validation_residuals":list(map(str,residuals))})
    experiments=[]
    for t in sorted(candidates):
        estimates={f:pred(f,r,t) for f,r in eligible}
        distances=[abs(a-b) for a,b in combinations(estimates.values(),2)]
        experiments.append({"step":t,"predictions":{k:str(v) for k,v in estimates.items()},
                            "distinguished_pairs":sum(d>2*tol for d in distances),
                            "minimum_pair_separation":str(min(distances)) if distances else None})
    experiments.sort(key=lambda r:(-r["distinguished_pairs"],-F(r["minimum_pair_separation"] or "0"),r["step"]))
    data={"models":models,"experiment_candidates":experiments,"selected_experiment":experiments[0] if experiments[0]["distinguished_pairs"] else None,
          "ambient":str(env),"initial_temperature":str(train[0]),"rate_grid":list(map(str,grid)),"tolerance":str(tol),
          "scope":"finite_grid_discrete_cooling_models","parameter_selection_uses_training_only":True,
          "validation_used_for_candidate_filtering":True,"measurement_executed":False,"physical_validation":False}
    return data|{"report_sha256":digest(data)}
