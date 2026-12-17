"""LOGOS FRONTIER 03: bounded scientific inference, without training or downloads."""
import argparse
import asyncio
import json
import random
from fractions import Fraction
from .contracts import ModelRequest
from .providers import LocalModel, ProviderError
from .logos_frontier_math import grade

def cases(seed, count):
    if not 1 <= count <= 256:
        raise ValueError("count must be 1..256")
    rng = random.Random(seed)
    for i in range(count):
        a,b,c = [rng.randint(2,20) for _ in range(3)]
        category = ("mechanics","electricity","conservation","measurement","experiment","hypothesis")[i%6]
        if category == "mechanics":
            prompt = f"A {a} kg object starts at rest. A constant net force of {b} N acts for {c} s. Find its final speed in m/s."
            expected = Fraction(b*c,a)
        elif category == "electricity":
            prompt = f"Two ideal resistors of {a} and {b} ohms are connected in parallel across {c} V. Find total current in amperes."
            expected = Fraction(c,a)+Fraction(c,b)
        elif category == "conservation":
            prompt = f"Mix {a} kg of water at 20 C with {b} kg at 80 C. Assume equal constant specific heat, no heat loss and no phase change. Find equilibrium temperature in C."
            expected = Fraction(20*a+80*b,a+b)
        elif category == "measurement":
            prompt = f"A rectangular sample has length {a} +/- 1 cm and width {b} +/- 1 cm. Assuming independent bounded errors, find maximum possible area in cm^2."
            expected = Fraction((a+1)*(b+1))
        else:
            if category == "experiment":
                correct = "Randomly assign plants to two light conditions while keeping water, species and temperature fixed."
                distractors = ["Change light and water simultaneously.","Compare different species with different light levels.","Measure one plant once without a comparison group."]
                prompt = "Which design best isolates the effect of light on plant growth?"
            else:
                correct = "The stated universal hypothesis is contradicted if the measurement and conditions are valid."
                distractors = ["One counterexample proves the hypothesis universal.","Ignore the measurement because the hypothesis is universal.","The counterexample establishes a unique alternative law."]
                prompt = f"A hypothesis predicts every sample under condition C exceeds {a+20} units. A validated measurement under C gives {a} units. What follows?"
            options = [correct,*distractors]
            rng.shuffle(options)
            expected = "ABCD"[options.index(correct)]
            prompt += "\n"+"\n".join(f"{k}. {v}" for k,v in zip("ABCD",options))
        prompt += "\nReply only with "+("an integer or exact fraction p/q." if isinstance(expected,Fraction) else "the option letter.")
        yield i,category,prompt,expected

async def evaluate(model, seed, count):
    rows=[]
    for ident, category, prompt, expected in cases(seed,count):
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
                scope="bounded synthetic science diagnostic; experimental-design templates repeat; not held-out",
                scientific_discovery_certified=False,general_reasoning_certified=False)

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
