"""Generated dimensional regression with independent integer/rational oracles."""
import json
import random
from fractions import Fraction
from .sapiens_dimensions import calculate
def run(seed=20261219,count=40):
    if not 1<=count<=100:raise ValueError("Invalid count")
    rng=random.Random(seed);failures=[];passed=0;total=0
    for _ in range(count):
        a,b=rng.randint(1,80),rng.randint(1,60)
        for values,expression,target,expected in (
            ([(a,"km"),(b,"m")],"N1+N2","m",a*1000+b),
            ([(a*18,"km/h"),(b,"s")],"N1*N2","m",a*5*b),
            ([(a,"h"),(b,"min")],"N1+N2","min",60*a+b),
            ([(a,"L"),(b,"mL")],"N1+N2","L",Fraction(a)+Fraction(b,1000)),
            ([(a,"kg"),(b,"m/s^2")],"N1*N2","N",a*b)):
            total+=1
            r=calculate([{"value":str(v),"unit":u} for v,u in values],expression,target)
            ok=r["status"]=="solved" and r["answer"]==str(expected) and r["dimension_checked"]
            passed+=int(ok)
            if not ok:failures.append({"inputs":values,"expected":str(expected),"actual":r})
    return {"suite":"dimension-regression","passed":passed,"total":total,"failures":failures,"external_evaluation":False}

if __name__=="__main__":
    r=run();print(json.dumps(r,indent=2));raise SystemExit(0 if r["passed"]==r["total"] else 1)
