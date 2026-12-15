"""Exact monic polynomial GCD and Bezout certificate over rational numbers."""
from fractions import Fraction as F
from .sapiens_symbolic import polynomial,trim,encode
from .logos_proofs import add,multiply
from .science import digest

def check_bounds(p):
    if len(p)>25 or any(max(v.numerator.bit_length(),v.denominator.bit_length())>2048 for v in p):
        raise ValueError("Polynomial intermediate exceeds budget")
    return p

def subtract(a,b):return check_bounds(add(a,[-x for x in b]))
def divmod_poly(a,b):
    if b==[0]:raise ValueError("Zero divisor")
    r=a[:];q=[F(0)]*max(1,len(a)-len(b)+1)
    while r!=[0] and len(r)>=len(b):
        degree=len(r)-len(b);factor=r[-1]/b[-1];q[degree]+=factor
        for j,c in enumerate(b):r[j+degree]-=factor*c
        r=check_bounds(trim(r))
    return check_bounds(trim(q)),r

def gcd_certificate(left,right):
    a,b=polynomial(left),polynomial(right)
    if a==[0] and b==[0]:raise ValueError("At least one nonzero polynomial required")
    old,r=a,b;s,t=[F(1)],[F(0)];u,v=[F(0)],[F(1)];iterations=0
    while r!=[0]:
        q,rem=divmod_poly(old,r)
        old,r=r,rem;s,t=t,subtract(s,multiply(q,t));u,v=v,subtract(u,multiply(q,v));iterations+=1
        if iterations>14:raise RuntimeError("Euclidean iteration bound exceeded")
    lead=old[-1]
    g,S,T=[check_bounds([x/lead for x in p]) for p in (old,s,u)]
    aq,ar=divmod_poly(a,g);bq,br=divmod_poly(b,g)
    if ar!=[0] or br!=[0] or add(multiply(a,S),multiply(b,T))!=g or multiply(aq,g)!=a or multiply(bq,g)!=b:
        raise RuntimeError("Bezout certificate failed")
    data={"gcd":encode(g),"bezout_left":encode(S),"bezout_right":encode(T),
          "left_quotient":encode(aq),"right_quotient":encode(bq),"iterations":iterations,
          "monic":True,"bezout_identity_verified":True,"divisibility_verified":True,
          "scope":"univariate_rational_polynomials_ascending_coefficients"}
    return data|{"certificate_sha256":digest(data)}
