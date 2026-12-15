"""Bounded O(n) tridiagonal solve, no dense matrix allocation."""
import math
from .cosmos_compute import number
from .science import digest

def solve(lower,diagonal,upper,vector):
    if not isinstance(diagonal,list) or not 2<=len(diagonal)<=4096:
        raise ValueError("Dimension must be 2–4096")
    n=len(diagonal)
    if any(not isinstance(v,list) or len(v)!=m for v,m in ((lower,n-1),(upper,n-1),(vector,n))):
        raise ValueError("Invalid tridiagonal dimensions")
    l,d,u,b=([float(number(x)) for x in v] for v in (lower,diagonal,upper,vector))
    margins=[abs(d[i])-(abs(l[i-1]) if i else 0)-(abs(u[i]) if i<n-1 else 0) for i in range(n)]
    # Strict row diagonal dominance guarantees nonsingularity; also gives a residual error bound.
    margin=min(margins)
    if margin<=1e-8:raise ValueError("Strict diagonal dominance required")
    c=d[:];rhs=b[:]
    for i in range(1,n):
        if abs(c[i-1])<1e-12:raise ValueError("Numerical pivot too small")
        factor=l[i-1]/c[i-1];c[i]-=factor*u[i-1];rhs[i]-=factor*rhs[i-1]
    if abs(c[-1])<1e-12:raise ValueError("Numerical pivot too small")
    x=[0.]*n;x[-1]=rhs[-1]/c[-1]
    for i in range(n-2,-1,-1):
        if abs(c[i])<1e-12:raise ValueError("Numerical pivot too small")
        x[i]=(rhs[i]-u[i]*x[i+1])/c[i]
    if any(not math.isfinite(v) for v in x):raise RuntimeError("Nonfinite solution")
    residual=max(abs(math.fsum([d[i]*x[i],l[i-1]*x[i-1] if i else 0.,u[i]*x[i+1] if i<n-1 else 0.,-b[i]])) for i in range(n))
    scale=max(abs(z) for z in b)+max(abs(z) for z in x)*max(abs(d[i])+(abs(l[i-1]) if i else 0)+(abs(u[i]) if i<n-1 else 0) for i in range(n))
    data={"dimension":n,"solution":x,"absolute_residual":residual,"relative_backward_error":residual/scale if scale else residual,
          "diagonal_dominance_margin":margin,"estimated_forward_error_bound":residual/margin,
          "bound_includes_roundoff":False,"method":"thomas_tridiagonal","work_complexity":"O(n)","storage_complexity":"O(n)",
          "performance_benchmarked":False,"gpu_used":False}
    return data|{"report_sha256":digest(data)}
