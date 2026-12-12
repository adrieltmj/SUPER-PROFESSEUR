"""Explicit operator-only live model smoke test. Never downloads or trains models."""
import argparse
import asyncio
import json
from .providers import LocalModel,ProviderError
from .contracts import ModelRequest

# Fixed diagnostic, not independent or held-out; strict answers avoid grading by the tested model.
CASES=(("arithmetic","Réponds uniquement par un entier : 19 + 23","42"),
       ("logic","Reply only YES or NO. If P implies Q and P is true, must Q be true?","YES"),
       ("context","Réponds uniquement par le mot mémorisé. Le mot est orange. Quel est le mot ?","orange"),
       ("physics","Réponds uniquement par un entier : distance en mètres parcourue à 3 m/s pendant 4 s.","12"))

async def evaluate_model(model):
    outcomes=[]
    for ident,prompt,expected in CASES:
        try:
            result=await model.generate(ModelRequest(prompt,64))
            passed=result.text.strip().casefold()==expected.casefold()
            outcomes.append({"id":ident,"passed":passed})
        except ProviderError:
            outcomes.append({"id":ident,"passed":False,"error":"provider_unavailable"})
    return {"passed":sum(x["passed"] for x in outcomes),"total":len(outcomes),"cases":outcomes,
            "scope":"live model fixed diagnostic only","general_intelligence_certified":False}

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("models",nargs="+")
    parser.add_argument("--allow-local-inference",action="store_true")
    args=parser.parse_args()
    if not args.allow_local_inference or not 1<=len(args.models)<=2:
        parser.error("Explicit permission and one or two installed local model identifiers required")
    reports=[]
    for name in args.models:
        reports.append({"model":name,**asyncio.run(evaluate_model(LocalModel(name)))})
    print(json.dumps(reports,indent=2))
    return 0 if all(r["passed"]==r["total"] for r in reports) else 1

if __name__=="__main__":
    raise SystemExit(main())
