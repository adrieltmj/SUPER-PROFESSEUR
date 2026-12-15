"""Exact polynomial division certificates over rational coefficients."""
from fractions import Fraction as F
from .sapiens_symbolic import polynomial,trim,encode,evaluate
from .science import digest

def multiply(a,b):
    out=[F(0)]*(len(a)+len(b)-1)
    for i,x in enumerate(a):
        for j,y in enumerate(b):out[i+j]+=x*y
    return trim(out)

def add(a,b):
    return trim([(a[i] if i<len(a) else 0)+(b[i] if i<len(b) else 0) for i in range(max(len(a),len(b)))])

def division(dividend,divisor):
    a,b=polynomial(dividend),polynomial(divisor)
    if b==[0]:raise ValueError("Zero polynomial divisor")
    r=a[:];q=[F(0)]*max(1,len(a)-len(b)+1);steps=[]
    while r!=[0] and len(r)>=len(b):
        degree=len(r)-len(b);factor=r[-1]/b[-1]
        q[degree]+=factor
        previous=len(r)
        for j,c in enumerate(b):r[j+degree]-=factor*c
        r=trim(r)
        if r!=[0] and len(r)>=previous:raise RuntimeError("Division did not reduce degree")
        if len(steps)>=13:raise RuntimeError("Division exceeds degree bound")
        steps.append({"power":degree,"factor":str(factor),"remainder":encode(r)})
    q=trim(q)
    degree_ok=r==[0] or len(r)<len(b)
    reconstruction=add(multiply(b,q),r)==a
    # Alternate evaluation checks across enough points to identify a polynomial.
    bound=max(len(a),len(b)+len(q)-1,len(r))
    values=all(evaluate(a,F(i))==evaluate(b,F(i))*evaluate(q,F(i))+evaluate(r,F(i)) for i in range(bound))
    if not (degree_ok and reconstruction and values):raise RuntimeError("Division certificate failed")
    data={"dividend":encode(a),"divisor":encode(b),"quotient":encode(q),"remainder":encode(r),"steps":steps,
          "coefficient_identity_verified":True,"evaluation_points_checked":bound,"remainder_degree_verified":True,
          "scope":"univariate_rational_polynomial_division","verified":True}
    return data|{"certificate_sha256":digest(data)}

def verify(dividend,divisor,quotient,remainder):
    # User certificates use the same input bounds as other symbolic tools.
    a,b,q,r=map(polynomial,(dividend,divisor,quotient,remainder))
    if b==[0]:raise ValueError("Zero polynomial divisor")
    ok=(r==[0] or len(r)<len(b)) and add(multiply(b,q),r)==a
    return {"verified":ok,"scope":"bounded_polynomial_division_identity"}
