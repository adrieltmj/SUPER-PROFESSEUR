"""LOGOS FRONTIER 05: bounded abstract rule induction, not ARC-AGI."""
import argparse
import asyncio
import json
import itertools
import random
from .contracts import ModelRequest
from .providers import LocalModel, ProviderError

def cases(seed, count):
    if not 1 <= count <= 256:
        raise ValueError("count must be 1..256")
    rng = random.Random(seed)
    for i in range(count):
        category = ("affine","alternating","permutation","symbol_mapping","composition","analogy")[i%6]
        a,b = rng.sample(range(2,10),2)
        if category == "affine":
            xs = rng.sample(range(1,30),4)
            examples = [(x,a*x+b) for x in xs[:3]]
            query = xs[3]
            expected = str(a*query+b)
            family = "A single affine integer rule y=m*x+k."
        elif category == "alternating":
            start = rng.randint(0,20)
            seq = [start]
            for j in range(6):
                seq.append(seq[-1]+(a if j%2==0 else -b))
            examples = [(j, v) for j,v in enumerate(seq[:6])]
            query = 6
            expected = str(seq[6])
            family = "Alternating two fixed signed increments; index starts at zero."
        elif category == "permutation":
            order = rng.sample(range(4),4)
            pool = ["".join(p) for p in itertools.permutations("ABCDEFGH",4)]
            samples = rng.sample(pool,4)
            transform = lambda s: "".join(s[j] for j in order)
            examples = [(s,transform(s)) for s in samples[:3]]
            query = samples[3]
            expected = transform(query)
            family = "A fixed permutation of the four character positions."
        elif category == "symbol_mapping":
            src = "ABCD"
            dst = rng.sample("WXYZ",4)
            mapping = dict(zip(src,dst))
            examples = [(x,mapping[x]) for x in src]
            query = "".join(rng.choices(src,k=6))
            expected = "".join(mapping[x] for x in query)
            family = "Apply the same substitution independently to every character."
        elif category == "composition":
            # Identify two affine maps separately, then compose in stated order.
            f = [(x,a*x+b) for x in (0,1,3)]
            g = [(x,b*x-a) for x in (0,1,3)]
            query = rng.randint(4,20)
            expected = str(b*(a*query+b)-a)
            prompt = f"F examples: {f}. G examples: {g}. Both are affine. Find G(F({query})). Reply only with the integer."
            yield i,category,prompt,expected
            continue
        else:
            # Analogical transfer under a fixed position-independent cyclic shift.
            shift = rng.randint(1,9)
            def transform(s):
                return "".join(chr(65+(ord(c)-65+shift)%26) for c in s)
            samples = ["".join(rng.choices("ABCDEFGHIJKLMNOPQRSTUVWXYZ",k=5)) for _ in range(4)]
            examples = [(s,transform(s)) for s in samples[:3]]
            query = samples[3]
            expected = transform(query)
            family = "One fixed cyclic alphabet shift applied to each letter."
        prompt = f"Rule family: {family} Examples (input, output): {examples}. New input: {query}. Reply only with the output, without explanation."
        yield i,category,prompt,expected

async def evaluate(model,seed,count):
    rows=[]
    for ident,category,prompt,expected in cases(seed,count):
        row=dict(id=ident,category=category,expected=expected)
        try:
            result=await model.generate(ModelRequest(prompt,128))
            answer=result.text
            row.update(answer=answer,passed=answer.strip()==expected)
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
                scope="synthetic rule families disclosed; not independent held-out or ARC-AGI",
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
