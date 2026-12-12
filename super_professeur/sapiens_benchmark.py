"""Reproducible bounded baseline. Not a general intelligence benchmark."""
import json
from .sapiens import Step,execute_plan

CASES=(
 ("fraction",Step("a","arithmetic",{"operation":"add","a":"1/3","b":"1/6"}),"result","1/2"),
 ("linear",Step("a","linear",{"a":"3","b":"2","c":"11"}),"solution","3"),
 ("system",Step("a","linear_system",dict(a="2",b="1",c="5",d="1",e="-1",f="1")),"x","2"),
 ("mean",Step("a","statistics",{"values":["1","2","3","4"]}),"mean","5/2"),
 ("modus-ponens",Step("a","logic",{"premises":["P",["implies","P","Q"]],"conclusion":"Q"}),"entailed",True),
 ("invalid-converse",Step("a","logic",{"premises":[["implies","P","Q"],"Q"],"conclusion":"P"}),"entailed",False),
 ("energy",Step("a","science",{"protocol":"kinetic-energy-v1","inputs":{"mass":"2","velocity":"3"}}),"results",{"energy_J":"9"}),
 ("abstention",Step("a","retrieve",{"topic":"xyzzy_unmatched_29867"}),"status","insufficient_evidence"),
)

def benchmark(knowledge):
    records=[]
    for ident,step,key,expected in CASES:
        output=execute_plan([step],knowledge)["steps"][0]["output"]
        records.append({"id":ident,"passed":output.get(key)==expected})
    return {"suite":"sapiens-bounded-v1","passed":sum(r["passed"] for r in records),"total":len(records),"cases":records,
            "scope":"fixed deterministic smoke benchmark","general_reasoning_certified":False,"live_model_evaluated":False}

def main():
    from .config import Settings
    from .storage import Store
    from .knowledge import Knowledge
    store=Store(Settings.from_env().database);store.initialize()
    k=Knowledge(store);k.initialize()
    r=benchmark(k)
    print(json.dumps(r,ensure_ascii=False,indent=2))
    return 0 if r["passed"]==r["total"] else 1

if __name__=="__main__":
    raise SystemExit(main())
