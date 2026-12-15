"""Bounded exact linear algebra, convex optimization and seeded uncertainty."""
from fractions import Fraction as F
import math
import random
from .math_tools import rational
from .science import digest

VERSION="cosmos-compute-v1"

def number(s):
    n=rational(s)
    if abs(n)>10000 or n.denominator>10000:
        raise ValueError("Number outside bounds")
    return n

def system(matrix,vector):
    if not isinstance(matrix,list) or not 1<=len(matrix)<=12:
        raise ValueError("Matrix dimension must be 1–12")
    n=len(matrix)
    if any(not isinstance(row,list) or len(row)!=n for row in matrix) or not isinstance(vector,list) or len(vector)!=n:
        raise ValueError("Square matrix and matching vector required")
    A=[[number(v) for v in row] for row in matrix]
    b=[number(v) for v in vector]
    aug=[row[:]+[v] for row,v in zip(A,b)]
    rank=0;det=F(1);pivots=[]
    for col in range(n):
        p=next((i for i in range(rank,n) if aug[i][col]),None)
        if p is None:
            continue
        if p!=rank:
            aug[p],aug[rank]=aug[rank],aug[p];det=-det
        v=aug[rank][col];det*=v
        aug[rank]=[x/v for x in aug[rank]]
        for i in range(n):
            if i!=rank:
                v=aug[i][col]
                aug[i]=[x-v*y for x,y in zip(aug[i],aug[rank])]
        pivots.append(col);rank+=1
    inconsistent=any(not any(row[:-1]) and row[-1] for row in aug)
    if rank<n:det=F(0)
    status="none" if inconsistent else "unique" if rank==n else "infinite"
    solution=None
    nullspace=[]
    if not inconsistent:
        x=[F(0)]*n
        for i,j in enumerate(pivots):x[j]=aug[i][-1]
        if any(sum(v*w for v,w in zip(row,x))!=target for row,target in zip(A,b)):
            raise RuntimeError("Residual check failed")
        solution=list(map(str,x))
        for free in set(range(n))-set(pivots):
            z=[F(0)]*n;z[free]=F(1)
            for i,j in enumerate(pivots):z[j]=-aug[i][free]
            if any(sum(v*w for v,w in zip(row,z)) for row in A):
                raise RuntimeError("Nullspace check failed")
            nullspace.append((free,list(map(str,z))))
    return {"status":status,"dimension":n,"rank":rank,"determinant":str(det),
            "particular_solution":solution,"nullspace_basis":[v for _,v in sorted(nullspace)],
            "residual_checked":solution is not None,"method":"exact_rational_gauss_jordan",
            "condition_number_estimated":False}

def minimize_quadratic(diagonal,linear,lower,upper):
    # Strictly convex separable objective; exact global box solution.
    if not isinstance(diagonal,list) or not 1<=len(diagonal)<=12:
        raise ValueError("Dimension must be 1–12")
    n=len(diagonal)
    if any(not isinstance(v,list) or len(v)!=n for v in (linear,lower,upper)):
        raise ValueError("Matching vectors required")
    q,b,lo,hi=([number(x) for x in v] for v in (diagonal,linear,lower,upper))
    if any(v<=0 for v in q) or any(l>h for l,h in zip(lo,hi)):
        raise ValueError("Positive curvature and ordered bounds required")
    x=[max(l,min(h,-v/a)) for a,v,l,h in zip(q,b,lo,hi)]
    gradient=[a*t+v for a,v,t in zip(q,b,x)]
    for t,g,l,h in zip(x,gradient,lo,hi):
        if l==h:continue
        if not ((t==l and g>=0) or (t==h and g<=0) or (l<t<h and g==0)):
            raise RuntimeError("Optimality check failed")
    objective=sum(a*t*t/2+v*t for a,v,t in zip(q,b,x))
    return {"solution":list(map(str,x)),"objective":str(objective),"gradient":list(map(str,gradient)),
            "global_minimum_verified":True,"scope":"strictly_convex_separable_quadratic_with_box_constraints"}

def uncertainty(model,a_low,a_high,b_low,b_high,samples=4096,seed=42):
    if model not in ("sum","product","kinetic_energy") or type(samples) is not int or not 128<=samples<=20000 or type(seed) is not int or not 0<=seed<2**32:
        raise ValueError("Invalid simulation configuration")
    al,ah,bl,bh=map(number,(a_low,a_high,b_low,b_high))
    if al>ah or bl>bh or (model=="kinetic_energy" and al<0):
        raise ValueError("Invalid uniform interval or mass")
    rng=random.Random(seed)
    out=[]
    for _ in range(samples):
        a=rng.uniform(float(al),float(ah));b=rng.uniform(float(bl),float(bh))
        out.append(a+b if model=="sum" else a*b if model=="product" else a*b*b/2)
    out.sort()
    mean=math.fsum(out)/samples
    variance=math.fsum((x-mean)**2 for x in out)/(samples-1)
    def quantile(p):
        i=p*(samples-1);j=math.floor(i);k=math.ceil(i)
        return out[j]+(out[k]-out[j])*(i-j)
    ea=(al+ah)/2;eb=(bl+bh)/2
    expected=ea+eb if model=="sum" else ea*eb if model=="product" else ea*(bl*bl+bl*bh+bh*bh)/6
    result={"model":model,"samples":samples,"seed":seed,"inputs":{"a":[str(al),str(ah)],"b":[str(bl),str(bh)]},
            "distribution_assumption":"independent_uniform_inputs","mean":mean,"standard_deviation":math.sqrt(variance),
            "mean_standard_error":math.sqrt(variance/samples),"analytic_mean":str(expected),
            "mean_absolute_error":abs(mean-float(expected)),
            "quantiles":{"p025":quantile(.025),"p50":quantile(.5),"p975":quantile(.975)},
            "quantile_scope":"simulated_output_distribution_not_confidence_interval_for_mean",
            "physical_validation":False,"method_version":VERSION}
    return {**result,"report_sha256":digest(result)}
