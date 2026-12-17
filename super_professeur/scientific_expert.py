"""Bounded offline expert tools with structured inputs and scoped results."""
import math

def optimize_quadratic(target,*,trials=80,seed=42):
    import optuna
    if not isinstance(target,list) or not 1<=len(target)<=5 or any(type(x) not in (int,float) or not math.isfinite(x) or abs(x)>10 for x in target):
        raise ValueError("invalid target")
    if type(trials) is not int or not 1<=trials<=200 or type(seed) is not int or not 0<=seed<2**32:
        raise ValueError("invalid optimization budget")
    study=optuna.create_study(sampler=optuna.samplers.TPESampler(seed=seed))
    def objective(trial):
        return sum((trial.suggest_float(f"x{i}",-10,10)-v)**2 for i,v in enumerate(target))
    study.optimize(objective,n_trials=trials,n_jobs=1,show_progress_bar=False)
    return {"parameters":study.best_params,"objective":study.best_value,"trials":len(study.trials),"global_optimum_proven":False}

def astronomical_distance(parallax_mas):
    from astropy.coordinates import Distance
    from astropy import units as u
    if type(parallax_mas) not in (int,float) or not math.isfinite(parallax_mas) or not 1e-6<=parallax_mas<=1e6:
        raise ValueError("positive bounded parallax required")
    distance=Distance(parallax=parallax_mas*u.mas)
    return {"parsecs":float(distance.to_value(u.pc)),"light_years":float(distance.to_value(u.lyr)),"measurement_uncertainty_propagated":False}

def convert_units(value,source,target):
    import pint
    allowed={"meter","kilometer","centimeter","millimeter","second","minute","hour","kilogram","gram","newton","joule","watt","pascal","kilopascal","meter/second","kilometer/hour"}
    if source not in allowed or target not in allowed or type(value) not in (int,float) or not math.isfinite(value) or abs(value)>1e15:
        raise ValueError("invalid unit conversion")
    u=pint.UnitRegistry()
    try:
        result=u.Quantity(value,source).to(target)
    except pint.DimensionalityError as exc:
        raise ValueError("incompatible dimensions") from exc
    return {"value":float(result.magnitude),"unit":target,"dimensionality":str(result.dimensionality)}

def shortest_path(edges,source,target):
    import networkx as nx
    if not isinstance(edges,list) or not 1<=len(edges)<=500:
        raise ValueError("invalid edge count")
    g=nx.Graph()
    def valid(node):
        return isinstance(node,str) and 1<=len(node)<=64
    for edge in edges:
        if not isinstance(edge,list) or len(edge)!=3:
            raise ValueError("invalid edge")
        a,b,w=edge
        if not valid(a) or not valid(b) or a==b or g.has_edge(a,b) or type(w) not in (float,int) or not math.isfinite(w) or not 0<=w<=1e8:
            raise ValueError("invalid graph edge")
        g.add_edge(a,b,weight=w)
    if not valid(source) or not valid(target) or source not in g or target not in g:
        raise ValueError("unknown endpoint")
    try:
        path=nx.shortest_path(g,source,target,weight="weight")
    except nx.NetworkXNoPath:
        return {"status":"disconnected"}
    return {"status":"found","path":path,"cost":float(nx.path_weight(g,path,weight="weight"))}

def predictive_regression(training,holdout):
    from sklearn.linear_model import Ridge
    from sklearn.metrics import mean_absolute_error
    import numpy as np
    def data(rows):
        if not isinstance(rows,list) or not 3<=len(rows)<=1000:
            raise ValueError("invalid sample count")
        for r in rows:
            if not isinstance(r,list) or not 2<=len(r)<=17 or any(type(v) not in (int,float) or not math.isfinite(v) or abs(v)>1e6 for v in r):
                raise ValueError("invalid sample")
        arr=np.asarray(rows,dtype=float)
        if arr.ndim!=2:
            raise ValueError("invalid shape")
        return arr
    a,b=data(training),data(holdout)
    if a.shape[1]!=b.shape[1] or {tuple(r[:-1]) for r in a}&{tuple(r[:-1]) for r in b}:
        raise ValueError("incompatible or overlapping partitions")
    model=Ridge(alpha=1.0).fit(a[:,:-1],a[:,-1])
    predictions=model.predict(b[:,:-1])
    return {"predictions":predictions.tolist(),"mae":float(mean_absolute_error(b[:,-1],predictions)),"holdout_count":len(b),"causality_proven":False,"independent_validation":False}
