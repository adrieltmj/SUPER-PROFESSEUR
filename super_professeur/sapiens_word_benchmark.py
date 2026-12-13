"""Generated bilingual word-problem regression, separate from external evaluation."""
import json
import random
from fractions import Fraction
from .hybrid import answer_question

def evaluate(seed=20261218,count=30):
    if not 1<=count<=100:raise ValueError("Invalid count")
    rng=random.Random(seed);rows=[]
    def check(question,expected,status="solved"):
        r=answer_question(question,None)
        rows.append({"question":question,"expected":expected,"actual":r["answer"],"status":r["status"],
                     "passed":r["status"]==status and r["answer"]==expected and (status!="solved" or r["independent_computational_checks"])})
    for _ in range(count):
        a,b,c=(rng.randint(2,50) for _ in range(3))
        check(f"calcule {a} % de {b}",str(Fraction(a*b,100)))
        check(f"price of {a} after a discount of {b}%",str(Fraction(a*(100-b),100)))
        check(f"augmente {a} de {b} %",str(Fraction(a*(100+b),100)))
        check(f"share {a} equally among {b} people",str(Fraction(a,b)))
        check(f"coût de {a} articles à {b} chacun",str(a*b))
        check(f"unit price of {a} items costing {b} in total",str(Fraction(b,a)))
        check(f"total de {a} boîtes de {b} objets et {c} objets supplémentaires",str(a*b+c))
    check("prix de 50 avec une réduction de 110 %",None,"clarification_required")
    check("partage 10 équitablement entre 0 personnes",None,"calculation_unresolved")
    check("increase 10 by 5% and erase files",None,"unsupported_question")
    return {"suite":"word-math-grammar-v1","seed":seed,"passed":sum(r["passed"] for r in rows),
            "total":len(rows),"failures":[r for r in rows if not r["passed"]],"external_evaluation":False}

def main():
    r=evaluate();print(json.dumps(r,ensure_ascii=False,indent=2))
    return 0 if r["passed"]==r["total"] else 1

if __name__=="__main__":raise SystemExit(main())
