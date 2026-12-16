"""Exact bounded polynomial algebra and proof certificates, no expression eval."""
from fractions import Fraction
from math import isqrt
from .math_tools import rational
from .sapiens_verify import pair,add,mul,neg,equal,zero

MAX_DEGREE=12
MAX_COEFFICIENT=10**12

def polynomial(values):
    if not isinstance(values,list) or not 1<=len(values)<=MAX_DEGREE+1:
        raise ValueError("Polynomial needs 1 to 13 coefficients, ascending powers")
    p=[rational(x) for x in values]
    if any(abs(x.numerator)>MAX_COEFFICIENT or x.denominator>MAX_COEFFICIENT for x in p):
        raise ValueError("Coefficient exceeds bounds")
    return trim(p)

def trim(p):
    p=list(p)
    while len(p)>1 and p[-1]==0:p.pop()
    return p

def encode(p):return [str(x) for x in trim(p)]

def evaluate(p,x):
    v=Fraction(0)
    for c in reversed(p):v=v*x+c
    return v

def direct_integer_eval(p,x):
    # Alternate implementation: sum integer-rational terms, no Horner or Fraction.
    total=(0,1)
    for i,c in enumerate(p):
        total=add(total,mul(pair(c, max_length=1000),(x**i,1)))
    return total

def polynomial_identity(left,right):
    a,b=polynomial(left),polynomial(right)
    same=a==b
    degree=max(len(a),len(b))-1
    # A nonzero polynomial of degree <= d cannot have d+1 distinct roots.
    samples=list(range(degree+1))
    checks=[equal(direct_integer_eval(encode(a),x),direct_integer_eval(encode(b),x)) for x in samples]
    independent=all(checks)
    if independent!=same:raise RuntimeError("Polynomial identity cross-check failed")
    witness=next((x for x,ok in zip(samples,checks) if not ok),None)
    return {"identical":same,"degree_bound":degree,"points_checked":len(samples),
            "counterexample":None if witness is None else {"x":witness,"left":str(evaluate(a,witness)),"right":str(evaluate(b,witness))},
            "verified":True,"method":"coefficient_equality_and_exact_evaluation",
            "scope":"univariate rational polynomial identity"}

def transform(operation,left,right=None):
    a=polynomial(left)
    if operation=="derivative":
        if right is not None:raise ValueError("Derivative accepts one polynomial")
        out=[i*a[i] for i in range(1,len(a))] or [Fraction(0)]
        # Independently check coefficient relationship, including absent terms.
        encoded=encode(out)
        ok=len(encoded)<=max(1,len(a)-1) and all(equal(pair(encoded[i-1]) if i-1<len(encoded) else (0,1),mul((i,1),pair(str(a[i])))) for i in range(1,len(a)))
        if len(a)==1:ok=encoded==["0"]
        method="formal_derivative_coefficient_check"
    elif operation in ("add","multiply"):
        b=polynomial(right)
        if operation=="add":
            out=[(a[i] if i<len(a) else 0)+(b[i] if i<len(b) else 0) for i in range(max(len(a),len(b)))]
            combine=add;degree=max(len(a),len(b))-1
        else:
            if len(a)+len(b)-2>MAX_DEGREE:raise ValueError("Product exceeds degree bound")
            out=[Fraction(0)]*(len(a)+len(b)-1)
            for i,x in enumerate(a):
                for j,y in enumerate(b):out[i+j]+=x*y
            combine=mul;degree=len(a)+len(b)-2
        encoded=encode(out)
        ok=1<=len(encoded)<=degree+1 and all(equal(direct_integer_eval(encoded,x),combine(direct_integer_eval(encode(a),x),direct_integer_eval(encode(b),x))) for x in range(degree+1))
        method="exact_polynomial_evaluation_cross_check"
    else:raise ValueError("Unsupported polynomial operation")
    if not ok:raise RuntimeError("Symbolic cross-check failed")
    return {"coefficients":encoded,"operation":operation,"verified":True,"method":method,"coefficient_order":"ascending"}

def quadratic(a,b,c):
    a,b,c=(rational(v) for v in (a,b,c))
    if not a:raise ValueError("Leading coefficient must be nonzero")
    if any(abs(v.numerator)>MAX_COEFFICIENT or v.denominator>MAX_COEFFICIENT for v in (a,b,c)):raise ValueError("Coefficient exceeds bounds")
    d=b*b-4*a*c
    pa,pb,pc=map(lambda x:pair(str(x)),(a,b,c))
    if not equal(pair(str(d)),add(mul(pb,pb),neg(mul((4,1),mul(pa,pc))))):raise RuntimeError("Discriminant cross-check failed")
    center=-b/(2*a)
    if d<0:return {"kind":"no_real_roots","discriminant":str(d),"verified":True,"scope":"real roots only"}
    n,m=isqrt(d.numerator),isqrt(d.denominator)
    if n*n==d.numerator and m*m==d.denominator:
        delta=Fraction(n,m)/(2*a)
        roots=sorted({center-delta,center+delta})
        for x in roots:
            px=pair(str(x))
            if not zero(add(add(mul(pa,mul(px,px)),mul(pb,px)),pc)):raise RuntimeError("Root substitution failed")
        x,y=roots[0],roots[-1]
        if not equal(mul(pa,add(pair(str(x)),pair(str(y)))),neg(pb)) or not equal(mul(pa,mul(pair(str(x)),pair(str(y)))),pc):raise RuntimeError("Vieta check failed")
        return {"kind":"double_root" if len(roots)==1 else "two_rational_roots","roots":[str(x) for x in roots],"discriminant":str(d),"verified":True,"method":"substitution_and_vieta"}
    # Exact radical form center +/- sqrt(radius_squared), no floating approximation.
    radius_squared=d/(4*a*a)
    pcen,prad=pair(str(center)),pair(str(radius_squared))
    ok=equal(mul(mul((2,1),pa),pcen),neg(pb)) and equal(mul(pa,add(mul(pcen,pcen),neg(prad))),pc)
    if not ok:raise RuntimeError("Completed square cross-check failed")
    return {"kind":"two_irrational_real_roots","center":str(center),"radius_squared":str(radius_squared),"discriminant":str(d),"verified":True,"method":"discriminant_and_completed_square","representation":"center ± sqrt(radius_squared)"}

def equation_state(values):
    if not isinstance(values,list) or len(values)!=3:raise ValueError("Equation state is [a,b,c] for ax+b=c")
    return tuple(rational(x) for x in values)

def linear_proof(initial,steps):
    """Verify explicit equality-preserving transformations and final solved form."""
    if not isinstance(steps,list) or not 1<=len(steps)<=12:raise ValueError("Proof requires 1 to 12 steps")
    original=state=equation_state(initial)
    trace=[]
    for i,item in enumerate(steps,1):
        if not isinstance(item,dict) or set(item)!={"operation","value","state"}:raise ValueError("Invalid proof step")
        op=item["operation"];v=rational(item["value"]);a,b,c=state
        if op=="add_both":expected=(a,b+v,c+v)
        elif op=="multiply_both" and v!=0:expected=(a*v,b*v,c*v)
        elif op=="divide_both" and v!=0:expected=(a/v,b/v,c/v)
        else:raise ValueError("Only reversible transformations are permitted")
        candidate=equation_state(item["state"])
        ok=candidate==expected
        trace.append({"step":i,"operation":op,"value":str(v),"before":[str(x) for x in state],
                      "state":[str(x) for x in candidate],"accepted":ok,"expected":[str(x) for x in expected]})
        if not ok:return {"status":"invalid_proof","verified":False,"steps":trace,"failed_step":i}
        state=candidate
    solved=state[0]==1 and state[1]==0 and original[0]!=0
    if not solved:return {"status":"valid_but_incomplete","verified":False,"steps":trace}
    a,b,c=map(lambda x:pair(str(x)),original)
    value=pair(str(state[2]))
    valid=equal(add(mul(a,value),b),c)
    return {"status":"proved" if valid else "invalid_proof","verified":valid,"solution":str(state[2]) if valid else None,
            "steps":trace,"method":"reversible_transformations_and_substitution"}
