"""Exact finite mathematical hypothesis search and counterexample certificates."""
from fractions import Fraction as F
from .genesis_discovery import number
from .science import digest

def sealed(data):return data|{"report_sha256":digest(data)}

def recurrence(training,validation):
    if not isinstance(training,list) or not 4<=len(training)<=16 or not isinstance(validation,list) or not 2<=len(validation)<=8:
        raise ValueError("Expected 4–16 fitting terms and 2–8 held-out terms")
    train=list(map(number,training));held=list(map(number,validation))
    models=[]
    # Search a first-order affine recurrence using two distinct preceding values.
    pairs=list(zip(train,train[1:]))
    a,b=pairs[0]
    other=next(((x,y) for x,y in pairs if x!=a),None)
    if other:
        x,y=other;m=(y-b)/(x-a);c=b-m*a
        if all(m*x+c==y for x,y in pairs):
            pred=[];v=train[-1]
            for _ in held:
                v=m*v+c;pred.append(v)
            models.append({"family":"affine_recurrence","parameters":{"multiplier":str(m),"offset":str(c)},
                           "predictions":list(map(str,pred)),"heldout_matches":pred==held})
    # Finite differences through degree three; extrapolate from the last observed column.
    levels=[train]
    for degree in range(1,4):
        levels.append([y-x for x,y in zip(levels[-1],levels[-1][1:])])
    for degree in range(4):
        if len(levels[degree])<2 or len(set(levels[degree]))!=1:continue
        state=[v[-1] for v in levels[:degree+1]];pred=[]
        for _ in held:
            for i in range(degree-1,-1,-1):state[i]+=state[i+1]
            pred.append(state[0])
        models.append({"family":"polynomial_difference_"+str(degree),"parameters":{"highest_difference":str(state[-1])},
                       "predictions":list(map(str,pred)),"heldout_matches":pred==held})
    return sealed({"candidates":models,"training_terms":len(train),"heldout_terms":len(held),
                   "scope":"finite_sequence_hypotheses","general_law_proved":False,"original_discovery_verified":False})

def counterexample(sample_x,coefficients,test_x,scale="1"):
    if not isinstance(sample_x,list) or not 2<=len(sample_x)<=8 or not isinstance(coefficients,list) or not 1<=len(coefficients)<=9:
        raise ValueError("Expected 2–8 sample locations and up to 9 coefficients")
    xs=list(map(number,sample_x));p=list(map(number,coefficients));z=number(test_x);k=number(scale)
    if len(set(xs))!=len(xs) or z in xs or not k:raise ValueError("Distinct sample and test points and nonzero scale required")
    # q = p + k product(x - sample_x), equal at all samples, unequal at test.
    product=[F(1)]
    for x in xs:
        new=[F(0)]*(len(product)+1)
        for i,c in enumerate(product):new[i]-=x*c;new[i+1]+=c
        product=new
    q=[(p[i] if i<len(p) else 0)+k*(product[i] if i<len(product) else 0) for i in range(max(len(p),len(product)))]
    def val(poly,x):
        total=F(0)
        for c in reversed(poly):total=total*x+c
        return total
    if any(val(p,x)!=val(q,x) for x in xs) or val(p,z)==val(q,z):raise RuntimeError("Counterexample identity failed")
    return sealed({"original":list(map(str,p)),"alternative":list(map(str,q)),
                   "sample_matches":[{"x":str(x),"y":str(val(p,x))} for x in xs],
                   "counterexample":{"x":str(z),"original":str(val(p,z)),"alternative":str(val(q,z))},
                   "finite_data_uniqueness_refuted":True,"scope":"univariate_rational_polynomials",
                   "physical_model_validated":False})
