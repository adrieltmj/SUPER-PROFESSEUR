"""Research instruments with bounded inputs and explicit mathematical scope."""
import math

def number(x,lo=-1e6,hi=1e6):
    if type(x) not in (int,float) or not math.isfinite(x) or not lo<=x<=hi:
        raise ValueError("numeric input outside bounds")
    return float(x)

def constrained_allocation(target,total):
    import cvxpy as cp
    import numpy as np
    if not isinstance(target,list) or not 1<=len(target)<=32:
        raise ValueError("invalid target size")
    a=np.array([number(v,0,1000) for v in target])
    total=number(total,0,1000)
    x=cp.Variable(len(a))
    problem=cp.Problem(cp.Minimize(cp.sum_squares(x-a)),[x>=0,cp.sum(x)==total])
    problem.solve(solver="CLARABEL",max_iter=200)
    if problem.status!="optimal" or x.value is None:
        raise ValueError("optimization not certified by solver")
    v=np.asarray(x.value)
    residual=float(abs(v.sum()-total))
    if not np.isfinite(v).all() or residual>1e-5 or min(v)<-1e-5:
        raise ValueError("infeasible numerical result")
    return {"allocation":v.tolist(),"objective":float(problem.value),"sum_residual":residual,
            "status":"numerical_optimum","formal_proof":False}

def product_uncertainty(a,a_std,b,b_std):
    from uncertainties import ufloat
    a,b=number(a),number(b)
    sa,sb=number(a_std,0,1e6),number(b_std,0,1e6)
    r=ufloat(a,sa)*ufloat(b,sb)
    return {"nominal":float(r.n),"standard_uncertainty":float(r.s),
            "method":"first-order independent-input propagation","correlations_included":False}

def beta_posterior(successes,trials,*,alpha=1.0,beta=1.0):
    import pymc as pm
    from scipy.stats import beta as beta_dist
    if type(trials) is not int or type(successes) is not int or not 0<=successes<=trials<=10000:
        raise ValueError("invalid binomial observations")
    a=number(alpha,0.1,1000)+successes
    b=number(beta,0.1,1000)+trials-successes
    # Exact conjugate update, no stochastic sampling or external model execution.
    dist=pm.Beta.dist(alpha=a,beta=b)
    mean=a/(a+b)
    log_density=float(pm.logp(dist,mean).eval())
    interval=beta_dist.ppf([0.025,0.975],a,b)
    if not math.isfinite(log_density):
        raise ValueError("nonfinite posterior density")
    return {"alpha":a,"beta":b,"mean":mean,"credible_interval_95":interval.tolist(),
            "log_density_at_mean":log_density,"method":"conjugate beta-binomial","assumptions":"independent Bernoulli trials; declared beta prior"}

def high_precision_sqrt(value,*,digits=50):
    import mpmath as mp
    if type(digits) is not int or not 15<=digits<=200:
        raise ValueError("invalid precision")
    if not isinstance(value,str) or not 1<=len(value)<=100:
        raise ValueError("decimal string required")
    import re
    if not re.fullmatch(r"[0-9]+(?:\.[0-9]+)?",value):
        raise ValueError("nonnegative decimal required")
    ctx=mp.mp.clone()
    ctx.dps=digits+10
    n=ctx.mpf(value)
    root=ctx.sqrt(n)
    return {"value":ctx.nstr(root,digits),"digits":digits,"method":"mpmath square root","exact_symbolic_proof":False}
