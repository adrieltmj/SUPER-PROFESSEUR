"""Structured scientific operations; no parsing or execution of arbitrary expressions."""
import math
from .logos_scientific_intelligence import rational

def polynomial_derivative(coefficients):
    import sympy as sp
    if not isinstance(coefficients,list) or not 1<=len(coefficients)<=17:
        raise ValueError("invalid coefficients")
    x=sp.Symbol("x")
    p=sum(sp.Rational(str(rational(c)))*x**i for i,c in enumerate(coefficients))
    d=sp.Poly(sp.diff(p,x),x)
    return {"derivative":str(d.as_expr()),"coefficients":[str(d.nth(i)) for i in range(max(1,len(coefficients)-1))],"method":"sympy exact polynomial differentiation"}

def _vector(values,maximum=1000):
    if not isinstance(values,list) or not 1<=len(values)<=maximum:
        raise ValueError("invalid vector length")
    if any(type(v) not in (int,float) or not math.isfinite(v) or abs(v)>1e8 for v in values):
        raise ValueError("invalid numeric value")
    return values

def linear_solve(matrix,vector):
    import numpy as np
    b=np.asarray(_vector(vector,32),dtype=float)
    if not isinstance(matrix,list) or len(matrix)!=len(b):
        raise ValueError("invalid matrix shape")
    a=np.asarray([_vector(row,32) for row in matrix],dtype=float)
    if a.shape!=(len(b),len(b)):
        raise ValueError("square matrix required")
    condition=float(np.linalg.cond(a))
    if not math.isfinite(condition) or condition>1e10:
        raise ValueError("ill-conditioned matrix")
    x=np.linalg.solve(a,b)
    return {"solution":x.tolist(),"residual_norm":float(np.linalg.norm(a@x-b)),"condition_number":condition,"method":"numpy solve"}

def oscillator(frequency,initial_position,initial_velocity,*,duration=5.0):
    from scipy.integrate import solve_ivp
    import numpy as np
    _vector([frequency,initial_position,initial_velocity,duration])
    if not 0<frequency<=10 or not 0<duration<=20 or max(abs(initial_position),abs(initial_velocity))>1000:
        raise ValueError("simulation bounds")
    t=np.linspace(0,duration,101)
    sol=solve_ivp(lambda t,y:[y[1],-frequency**2*y[0]],(0,duration),[initial_position,initial_velocity],t_eval=t,rtol=1e-8,atol=1e-10)
    if not sol.success:
        raise RuntimeError("integration failed")
    exact=initial_position*np.cos(frequency*t)+initial_velocity/frequency*np.sin(frequency*t)
    return {"time":t.tolist(),"position":sol.y[0].tolist(),"max_analytic_error":float(np.max(np.abs(sol.y[0]-exact))),"physical_validation":False,"method":"scipy solve_ivp"}

def entailment(variables,implications,facts,target):
    import z3
    if not isinstance(variables,list) or not 1<=len(variables)<=32 or any(not isinstance(v,str) or not v.isidentifier() or len(v)>32 for v in variables) or len(set(variables))!=len(variables):
        raise ValueError("invalid variables")
    if not isinstance(implications,list) or len(implications)>128 or not isinstance(facts,list) or len(facts)>32:
        raise ValueError("invalid constraints")
    vs={v:z3.Bool(v) for v in variables}
    solver=z3.Solver()
    solver.set(timeout=1000)
    for pair in implications:
        if not isinstance(pair,list) or len(pair)!=2 or any(v not in vs for v in pair):
            raise ValueError("invalid implication")
        solver.add(z3.Implies(vs[pair[0]],vs[pair[1]]))
    for v in facts:
        if v not in vs:
            raise ValueError("unknown fact")
        solver.add(vs[v])
    if target not in vs:
        raise ValueError("unknown target")
    solver.add(z3.Not(vs[target]))
    result=solver.check()
    return {"status":"entailed" if result==z3.unsat else "not_entailed" if result==z3.sat else "unknown","method":"z3 propositional satisfiability"}

def regression(x,y):
    import numpy as np
    import statsmodels.api as sm
    x=np.asarray(_vector(x),dtype=float)
    y=np.asarray(_vector(y),dtype=float)
    if len(x)!=len(y) or len(x)<5 or np.ptp(x)==0 or np.ptp(y)==0:
        raise ValueError("invalid regression sample")
    design=sm.add_constant(x,has_constant="add")
    if np.linalg.cond(design)>1e10:
        raise ValueError("ill-conditioned regression")
    fit=sm.OLS(y,design).fit()
    result={"intercept":float(fit.params[0]),"slope":float(fit.params[1]),"r_squared":float(fit.rsquared),"sample_size":len(x),"causality_proven":False,"method":"statsmodels OLS"}
    if any(not math.isfinite(result[k]) for k in ("intercept","slope","r_squared")):
        raise ValueError("nonfinite regression result")
    return result
