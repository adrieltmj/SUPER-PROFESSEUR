"""LOGOS FRONTIER 01: generated propositional entailment diagnostic."""
import argparse
import asyncio
import itertools
import json
import random
from .providers import LocalModel, ProviderError
from .contracts import ModelRequest

def cases(seed, count):
    if not 1 <= count <= 256:
        raise ValueError("count must be 1..256")
    rng = random.Random(seed)
    for i in range(count):
        names = rng.sample(["A","B","C","D","E","F","G","H"], 4)
        a,b,c,d = names
        edges = [(a,b),(b,c),(c,d)]
        facts = [a if i % 4 < 2 else d]
        target = (d,b,a,c)[i % 4]
        rng.shuffle(edges)
        worlds = [dict(zip(names, v)) for v in itertools.product([False,True], repeat=4)]
        valid = [w for w in worlds if all(w[f] for f in facts) and all(not w[x] or w[y] for x,y in edges)]
        expected = "YES" if all(w[target] for w in valid) else "NO"
        premises = "; ".join(f"{x} implies {y}" for x,y in edges)
        prompt = f"In classical propositional logic: {premises}; {facts[0]} is true. Must {target} be true in every satisfying assignment? Reply only YES or NO."
        yield i, prompt, expected

async def evaluate(model, seed, count):
    rows = []
    for ident, prompt, expected in cases(seed,count):
        try:
            result = await model.generate(ModelRequest(prompt,64))
            answer = result.text.strip().upper()
            rows.append(dict(id=ident, expected=expected, answer=answer, passed=answer==expected))
        except ProviderError:
            rows.append(dict(id=ident, expected=expected, passed=False, error="provider_unavailable"))
    return dict(seed=seed,total=count,passed=sum(r["passed"] for r in rows),
                completed=sum("error" not in r for r in rows),cases=rows,
                scope="generated narrow entailment diagnostic; not independent held-out",
                general_reasoning_certified=False)

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("model")
    parser.add_argument("--seed",type=int,required=True)
    parser.add_argument("--count",type=int,default=32,choices=range(1,257))
    parser.add_argument("--allow-local-inference",action="store_true")
    args=parser.parse_args()
    if not args.allow_local_inference:
        parser.error("explicit local inference permission required")
    report=asyncio.run(evaluate(LocalModel(args.model),args.seed,args.count))
    print(json.dumps(dict(model=args.model,**report),indent=2))
    return 0 if report["passed"]==report["total"] else 1

if __name__ == "__main__":
    raise SystemExit(main())
