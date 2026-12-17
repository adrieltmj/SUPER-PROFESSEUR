"""Restricted polynomial model discovery, not autonomous scientific novelty."""
from fractions import Fraction
from .logos_scientific_intelligence import Hypothesis, rational, evaluate, knowledge_record

def points(rows):
    if not isinstance(rows,(list,tuple)) or not 1<=len(rows)<=128:
        raise ValueError("invalid sample count")
    result=[(rational(x),rational(y)) for x,y in rows]
    if len({x for x,y in result})!=len(result):
        raise ValueError("duplicate input coordinates")
    return result

def interpolate(rows,degree):
    """Exact rational Gaussian elimination on a bounded Vandermonde system."""
    n=degree+1
    matrix=[[x**i for i in range(n)]+[y] for x,y in rows[:n]]
    for k in range(n):
        pivot=next(i for i in range(k,n) if matrix[i][k])
        matrix[k],matrix[pivot]=matrix[pivot],matrix[k]
        divisor=matrix[k][k]
        matrix[k]=[v/divisor for v in matrix[k]]
        for j in range(n):
            if j!=k:
                f=matrix[j][k]
                matrix[j]=[v-f*w for v,w in zip(matrix[j],matrix[k])]
    return tuple(str(matrix[i][-1]) for i in range(n))

def discover(training,holdout,*,max_degree=5):
    if type(max_degree) is not int or not 0<=max_degree<=5:
        raise ValueError("invalid degree")
    train,test=points(training),points(holdout)
    if len(train)<max_degree+2 or len(test)<3:
        raise ValueError("insufficient independent coordinates")
    if {x for x,y in train}&{x for x,y in test}:
        raise ValueError("training and holdout coordinates overlap")
    hypothesis=None
    degree=None
    for d in range(max_degree+1):
        try:
            candidate=Hypothesis("Polynomial candidate",interpolate(train,d))
        except ValueError:
            continue
        if all(evaluate(candidate,str(x))==y for x,y in train):
            hypothesis,degree=candidate,d
            break
    if hypothesis is None:
        return {"status":"no_exact_fit","novelty_proven":False,"teaching_as_fact_authorized":False}
    checks=[{"x":str(x),"observed":str(y),"predicted":str(evaluate(hypothesis,str(x))),
             "passed":evaluate(hypothesis,str(x))==y} for x,y in test]
    result=knowledge_record(hypothesis,checks)
    return {"status":"heldout_consistent" if all(r["passed"] for r in checks) else "heldout_rejected",
            "degree":degree,"coefficients":list(hypothesis.coefficients),"checks":checks,
            "record":result,"novelty_proven":False,"independent_review_required":True,
            "teaching_as_fact_authorized":False}

def reproduce(coefficients,observations):
    """Independent evaluation path using explicit powers instead of Horner."""
    h=Hypothesis("Reproduction",tuple(coefficients))
    rows=[]
    for x,y in points(observations):
        predicted=sum((rational(c)*x**i for i,c in enumerate(h.coefficients)),Fraction(0))
        rows.append({"x":str(x),"expected":str(y),"predicted":str(predicted),"passed":predicted==y})
    return {"checks":rows,"passed":sum(r["passed"] for r in rows),"total":len(rows),
            "independent_reviewer_verified":False}

def teaching_outline(result):
    if result.get("status")!="heldout_consistent":
        raise ValueError("only consistent candidates may be explained")
    h=Hypothesis("Candidate",tuple(result["coefficients"]))
    return {"status":"educational_hypothesis_not_established_fact",
            "coefficients":[str(rational(c)) for c in h.coefficients],
            "steps":["Collect distinct observations","Fit the lowest supported polynomial degree",
                     "Test on unused coordinates","Search for contradictory observations",
                     "Request independent reproduction before asserting a scientific law"],
            "teaching_as_fact_authorized":False}
