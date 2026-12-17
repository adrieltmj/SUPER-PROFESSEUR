"""LOGOS FRONTIER 04: bounded causal reasoning; no training or downloads."""
import argparse
import asyncio
import json
import random
from fractions import Fraction
from .contracts import ModelRequest
from .providers import LocalModel, ProviderError
from .logos_frontier_math import grade

def cases(seed,count):
    if not 1 <= count <= 256:
        raise ValueError("count must be 1..256")
    rng=random.Random(seed)
    for i in range(count):
        a,b,c=[rng.randint(2,12) for _ in range(3)]
        u,x=[rng.randint(-8,8) for _ in range(2)]
        category=("intervention","counterfactual","confounding","mediation","collider","identification")[i%6]
        if category=="intervention":
            prompt=f"In a causal model X=U, Y={a}X+{b}U. For U={u}, intervene to set X={x}. What is Y?"
            expected=Fraction(a*x+b*u)
        elif category=="counterfactual":
            observed=a*u+b*x+c
            prompt=f"A structural model Y={a}X+{b}U+{c} has observed X={u}, Y={observed}. Holding the inferred U fixed, what would Y be under do(X={x})?"
            expected=Fraction(a*x+b*x+c)
        elif category=="confounding":
            prompt=f"U is uniformly distributed over 0 and 1; X=U and Y={a}X+{b}U. What is E[Y|X=1]-E[Y|X=0] minus E[Y|do(X=1)]+E[Y|do(X=0)]? Interpret the expression as observational contrast minus interventional contrast."
            expected=Fraction(b)
        elif category=="mediation":
            prompt=f"Structural equations M={a}X and Y={b}M+{c}X hold. What is the total change in Y when do(X) increases by one unit?"
            expected=Fraction(a*b+c)
        elif category=="collider":
            prompt="A and B are independent fair binary variables. C=1 exactly when A or B is 1. What is P(A=1 | B=1,C=1) minus P(A=1 | B=0,C=1)?"
            expected=Fraction(-1,2)
        else:
            prompt="Only observational data on X and Y are available. An unobserved common cause may influence both. Does their association alone identify the causal effect without further assumptions? Reply YES or NO."
            expected="NO"
        if isinstance(expected,Fraction):
            prompt+=" Reply only with an integer or exact fraction p/q."
        yield i,category,prompt,expected

async def evaluate(model,seed,count):
    rows=[]
    for ident,category,prompt,expected in cases(seed,count):
        row=dict(id=ident,category=category,expected=str(expected))
        try:
            result=await model.generate(ModelRequest(prompt,128))
            answer=result.text
            passed=grade(answer,expected) if isinstance(expected,Fraction) else answer.strip().upper()==expected
            row.update(answer=answer,passed=passed)
        except ProviderError:
            row.update(passed=False,error="provider_unavailable")
        rows.append(row)
    groups={}
    for row in rows:
        group=groups.setdefault(row["category"],dict(total=0,passed=0,completed=0))
        group["total"]+=1
        group["passed"]+=int(row["passed"])
        group["completed"]+=int("error" not in row)
    return dict(seed=seed,total=count,passed=sum(r["passed"] for r in rows),
                completed=sum("error" not in r for r in rows),categories=groups,cases=rows,
                scope="synthetic causal diagnostic with repeated templates; not independent held-out",
                general_reasoning_certified=False)

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("model")
    parser.add_argument("--seed",type=int,required=True)
    parser.add_argument("--count",type=int,default=36,choices=range(1,257))
    parser.add_argument("--allow-local-inference",action="store_true")
    args=parser.parse_args()
    if not args.allow_local_inference:
        parser.error("explicit local inference permission required")
    report=asyncio.run(evaluate(LocalModel(args.model),args.seed,args.count))
    print(json.dumps(dict(model=args.model,**report),indent=2))
    return 0 if report["passed"]==report["total"] else 1

if __name__=="__main__":
    raise SystemExit(main())
