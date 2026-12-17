"""LOGOS FRONTIER 02: bounded generated mathematics diagnostic."""
import argparse
import asyncio
import json
import random
import re
from fractions import Fraction
from .providers import LocalModel, ProviderError
from .contracts import ModelRequest

def cases(seed, count):
    if not 1 <= count <= 256:
        raise ValueError("count must be 1..256")
    rng = random.Random(seed)
    for i in range(count):
        a,b,c,d = [rng.randint(2,29) for _ in range(4)]
        x = rng.randint(-20,20)
        y = rng.randint(-20,20)
        category = ("fraction","linear","system","polynomial","probability","sequence")[i%6]
        if category == "fraction":
            prompt = f"Compute ({a}/{b} + {c}/{d}) / ({a}/{d})."
            expected = (Fraction(a,b)+Fraction(c,d))/Fraction(a,d)
        elif category == "linear":
            prompt = f"Solve {a}(x + {b}) - {c} = {a*(x+b)-c}. Return x."
            expected = Fraction(x)
        elif category == "system":
            prompt = f"Solve {a}x + {b}y = {a*x+b*y}; {c}x - {d}y = {c*x-d*y}. Return x only."
            expected = Fraction(x)
        elif category == "polynomial":
            prompt = f"Evaluate the derivative of {a}t^3 - {b}t^2 + {c}t + {d} at t={x}."
            expected = Fraction(3*a*x*x-2*b*x+c)
        elif category == "probability":
            prompt = f"A bag has {a} red and {b} blue balls. Draw two without replacement. Probability both are red?"
            expected = Fraction(a*(a-1),(a+b)*(a+b-1))
        else:
            prompt = f"An arithmetic sequence has first term {a} and common difference {b}. Find the sum of its first {c} terms."
            expected = Fraction(c*(2*a+(c-1)*b),2)
        yield i, category, prompt+" Answer only with an integer or exact fraction p/q.", expected

def grade(answer, expected):
    value = answer.strip()
    if len(value)>128 or not re.fullmatch(r"[+-]?[0-9]+(?:/[1-9][0-9]*)?",value):
        return False
    return Fraction(value)==expected

async def evaluate(model, seed, count):
    rows=[]
    for ident, category, prompt, expected in cases(seed,count):
        row=dict(id=ident,category=category,expected=str(expected))
        try:
            result=await model.generate(ModelRequest(prompt,128))
            row.update(answer=result.text,passed=grade(result.text,expected))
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
                scope="generated bounded mathematics; not independent held-out; proofs not assessed",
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
