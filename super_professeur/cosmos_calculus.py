"""Exact rational polynomial interpolation and calculus, with checked certificates."""
from fractions import Fraction as F
from .sapiens_symbolic import polynomial,trim,encode,evaluate
from .cosmos_compute import number
from .science import digest

def add(a,b):
    return trim([(a[i] if i<len(a) else F(0))+(b[i] if i<len(b) else F(0)) for i in range(max(len(a),len(b)))])

def multiply(a,b):
    result=[F(0)]*(len(a)+len(b)-1)
    for i,x in enumerate(a):
        for j,y in enumerate(b):result[i+j]+=x*y
    return trim(result)

def interpolate(samples):
    if not isinstance(samples,list) or not 2<=len(samples)<=9:
        raise ValueError("Expected 2–9 samples")
    if any(not isinstance(r,dict) or set(r)!={"x","y"} for r in samples):raise ValueError("Invalid sample")
    pts=[(number(r["x"]),number(r["y"])) for r in samples]
    if len({x for x,y in pts})!=len(pts):raise ValueError("Distinct x required")
    result=[F(0)]
    for i,(x,y) in enumerate(pts):
        basis=[F(1)];den=F(1)
        for j,(z,_) in enumerate(pts):
            if i!=j:basis=multiply(basis,[-z,F(1)]);den*=x-z
        result=add(result,[c*y/den for c in basis])
    if any(evaluate(result,x)!=y for x,y in pts):raise RuntimeError("Interpolation verification failed")
    data={"coefficients":encode(result),"degree":len(result)-1,"coefficient_order":"ascending",
          "all_samples_reproduced":True,"unique_within_degree_bound":True,"degree_bound":len(pts)-1,
          "general_law_verified":False}
    return data|{"report_sha256":digest(data)}

def calculus(coefficients,lower,upper,at):
    p=polynomial(coefficients)
    a,b,x=map(number,(lower,upper,at))
    d=[i*p[i] for i in range(1,len(p))] or [F(0)]
    primitive=[F(0)]+[c/(i+1) for i,c in enumerate(p)]
    if [i*primitive[i] for i in range(1,len(primitive))]!=p:raise RuntimeError("Primitive check failed")
    integral=evaluate(primitive,b)-evaluate(primitive,a)
    alternate=sum(c*(b**(i+1)-a**(i+1))/(i+1) for i,c in enumerate(p))
    if integral!=alternate or evaluate(d,x)!=sum(i*p[i]*x**(i-1) for i in range(1,len(p))):
        raise RuntimeError("Calculus cross-check failed")
    data={"derivative":encode(d),"antiderivative_zero_constant":encode(primitive),
          "value_at":str(evaluate(p,x)),"derivative_at":str(evaluate(d,x)),
          "definite_integral":str(integral),"bounds":[str(a),str(b)],"at":str(x),
          "coefficient_order":"ascending","verified":True,"scope":"rational_univariate_polynomials"}
    return data|{"report_sha256":digest(data)}
