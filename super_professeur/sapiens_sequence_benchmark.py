"""Seeded composite arithmetic and negative-case benchmark; internal, not external."""
import random
import json
from .hybrid import answer_question

def evaluate(knowledge,seed=20261215,count=40):
    if not 1<=count<=100:raise ValueError("Invalid count")
    rng=random.Random(seed);cases=[]
    def check(q,answer,status="solved"):
        r=answer_question(q,knowledge)
        cases.append({"question":q,"expected":answer,"actual":r["answer"],"status":r["status"],"passed":r["status"]==status and r["answer"]==answer})
    for _ in range(count):
        a,b,c,d=(rng.randint(2,30) for i in range(4))
        check(f"additionne {a} et {b} puis multiplie le résultat par {c}",str((a+b)*c))
        check(f"add {a} and {b} then subtract {c} from the result",str(a+b-c))
        check(f"calcule {a} * {b} puis ajoute {c} puis soustrais {d}",str(a*b+c-d))
        check(f"multiply {a} by {b} then divide the result by {b}",str(a))
    for q in ("add 2 and 3 then delete files","add 2 and 3 then multiply 4","add 2 and 3 then subtract 4 to the result","explain history then add 2 and 3"):
        check(q,None,"unsupported_question")
    return {"suite":"sapiens-sequence-v1","seed":seed,"passed":sum(x["passed"] for x in cases),"total":len(cases),"failures":[x for x in cases if not x["passed"]],"scope":"generated controlled-grammar internal tests"}

def main():
    from .config import Settings
    from .storage import Store
    from .knowledge import Knowledge
    s=Store(Settings.from_env().database);s.initialize()
    k=Knowledge(s);k.initialize()
    r=evaluate(k);print(json.dumps(r,ensure_ascii=False,indent=2))
    return 0 if r["passed"]==r["total"] else 1

if __name__=="__main__":raise SystemExit(main())
