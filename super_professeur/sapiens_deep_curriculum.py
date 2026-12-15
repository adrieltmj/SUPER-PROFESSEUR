"""Bounded proof and causal curriculum using existing exact verifiers."""
import argparse
from collections import Counter
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import random
import tempfile
from .science import canonical,digest
from .math_tools import rational
from .sapiens_symbolic import linear_proof,polynomial_identity
from .sapiens_proofs import proof,checked_entailment
from .sapiens_causal import compare

VERSION="deep-reasoning-v1"
SEED=20261217
FAMILIES={"algebra":("linear","scaled_linear"),"deduction":("chain","contrapositive"),
          "counterexample":("polynomial","converse"),"causality":("confounding","direct_effect")}

def build(family,a,b,c):
    if family in ("linear","scaled_linear"):
        initial=list(map(str,(a,b,a*c+b)))
        if family=="linear":
            steps=[{"operation":"add_both","value":str(-b),"state":[str(a),"0",str(a*c)]},
                   {"operation":"divide_both","value":str(a),"state":["1","0",str(c)]}]
        else:
            steps=[{"operation":"divide_both","value":str(a),"state":["1",str(Fraction(b,a)),str(Fraction(a*c+b,a))]},
                   {"operation":"add_both","value":str(-Fraction(b,a)),"state":["1","0",str(c)]}]
        return {"initial":initial},{"steps":steps}
    if family=="chain":
        p,q,r=f"P{a}",f"Q{b}",f"R{c}"
        premises=[p,["implies",p,q],["implies",q,r]]
        return {"premises":premises,"conclusion":r},{"steps":[{"rule":"modus_ponens","refs":[0,1],"expression":q},{"rule":"modus_ponens","refs":[3,2],"expression":r}]}
    if family=="contrapositive":
        p,q,r=f"P{a}",f"Q{b}",f"R{c}"
        premises=[["implies",p,q],["implies",q,r],["not",r]]
        return {"premises":premises,"conclusion":["not",p]},{"steps":[{"rule":"modus_tollens","refs":[1,2],"expression":["not",q]},{"rule":"modus_tollens","refs":[0,3],"expression":["not",p]}]}
    if family=="polynomial":
        # Difference = c*x, so x=1 is a valid counterexample, x=0 is not.
        left=list(map(str,(a,b+c,1)))
        right=list(map(str,(a,b,1)))
        return {"left":left,"right":right},{"x":"1","left_value":str(a+b+c+1),"right_value":str(a+b+1)}
    if family=="converse":
        p,q,r=f"P{a}",f"Q{b}",f"R{c}"
        premises=[["implies",p,q],q,["implies",r,q]]
        return {"premises":premises,"conclusion":p},{"assignment":{p:False,q:True,r:False}}
    if family in ("confounding","direct_effect"):
        # All parameters affect task identity; no empirical causal claim.
        p=str(Fraction(a,a+b+c))
        noise={"U":p,"V":str(Fraction(b,b+c))}
        equations={"X":"U","Y":"U" if family=="confounding" else ["or","X","V"]}
        data={"noise":noise,"equations":equations,"outcome":"Y","treatment":"X"}
        effect="0" if family=="confounding" else str(1-Fraction(b,b+c))
        return data,{"observational_difference":"1" if family=="confounding" else effect,"average_causal_effect":effect}
    raise ValueError("Unknown family")

def accepts(family,problem,answer):
    if not isinstance(answer,dict):
        return False
    try:
        if family in ("linear","scaled_linear"):
            return set(answer)=={"steps"} and linear_proof(problem["initial"],answer["steps"])["verified"] is True
        if family in ("chain","contrapositive"):
            return set(answer)=={"steps"} and proof(problem["premises"],problem["conclusion"],answer["steps"])["verified"] is True
        if family=="polynomial":
            if set(answer)!={"x","left_value","right_value"}:
                return False
            x=rational(answer["x"])
            if abs(x)>1000:
                return False
            left,right=(sum(rational(v)*x**i for i,v in enumerate(problem[k])) for k in ("left","right"))
            return not polynomial_identity(problem["left"],problem["right"])["identical"] and left!=right and left==rational(answer["left_value"]) and right==rational(answer["right_value"])
        if family=="converse":
            if set(answer)!={"assignment"} or not isinstance(answer["assignment"],dict):
                return False
            env=answer["assignment"]
            p=problem["conclusion"];q=problem["premises"][1];r=problem["premises"][2][1]
            if set(env)!={p,q,r} or any(type(v) is not bool for v in env.values()):
                return False
            verdict=checked_entailment(problem["premises"],p)
            return verdict["premises_satisfiable"] and not verdict["entailed"] and (not env[p] or env[q]) and env[q] and (not env[r] or env[q]) and not env[p]
        if family in ("confounding","direct_effect"):
            keys={"observational_difference","average_causal_effect"}
            if set(answer)!=keys:return False
            result=compare(**problem)
            return all(rational(answer[k])==rational(result[k]) for k in keys)
    except (ValueError,TypeError,KeyError,IndexError,AttributeError,RecursionError,ZeroDivisionError):
        return False
    return False

INSTRUCTIONS={
"algebra":("Résous ax+b=c par transformations réversibles. Retourne steps avec operation, value et state [a,b,c].","Solve ax+b=c with reversible transformations. Return steps with operation, value and state [a,b,c]."),
"deduction":("Démontre la conclusion par étapes. Retourne steps avec rule, refs (indices à partir de zéro) et expression.","Prove the conclusion step by step. Return steps with rule, refs (zero-based indices) and expression."),
"polynomial":("Réfute l'identité des polynômes (coefficients en puissances croissantes). Donne x, left_value et right_value sous forme rationnelle.","Disprove the polynomial identity (ascending coefficients). Give rational x, left_value and right_value."),
"converse":("Donne assignment, une affectation booléenne qui satisfait les prémisses et réfute la conclusion.","Give assignment, a Boolean assignment satisfying the premises and falsifying the conclusion."),
"causality":("Dans ce modèle booléen supposé, calcule observational_difference et average_causal_effect, en fractions exactes. Les bruits sont indépendants.","In this assumed Boolean model compute observational_difference and average_causal_effect as exact fractions. Noise variables are independent.")
}

def generate():
    rng=random.Random(SEED);result={};seen=set()
    for split,n,lo,hi in (("train",32,2,20),("validation",8,21,30),("transfer",8,31,40)):
        rows=[]
        for domain,families in FAMILIES.items():
            family=families[split=="transfer"]
            for lang,li in (("fr",0),("en",1)):
                count=0
                for _ in range(10000):
                    if count==n:break
                    a,b,c=(rng.randint(lo,hi) for _ in range(3))
                    problem,answer=build(family,a,b,c)
                    instruction=INSTRUCTIONS[family if domain=="counterexample" else domain][li]
                    prompt=instruction+"\n"+canonical(problem)
                    if prompt in seen:continue
                    if not accepts(family,problem,answer):
                        raise RuntimeError("Canonical proof rejected")
                    row={"split":split,"domain":domain,"family":family,"language":lang,"prompt":prompt,
                         "problem":problem,"answer":answer,"origin":"original_synthetic_template"}
                    row["id"]=digest(row)
                    rows.append(row);seen.add(prompt);count+=1
                if count!=n:raise RuntimeError("Sampling exhausted")
        result[split]=rows
    return result

def validate(splits):
    if splits!=generate():raise ValueError("Noncanonical dataset")
    counts={k:len(v) for k,v in splits.items()}
    if counts!={"train":256,"validation":64,"transfer":64}:raise ValueError("Invalid counts")
    return {"version":VERSION,"counts":counts,"corpus_sha256":digest(splits),"training_performed":False,
            "independent_semantic_review":False,"empirical_causality_verified":False}

def grade(split,outputs):
    if split not in ("validation","transfer"):raise ValueError("Evaluation split required")
    rows=generate()[split]
    if not isinstance(outputs,list) or len(outputs)!=len(rows):raise ValueError("Complete outputs required")
    found={}
    for o in outputs:
        if not isinstance(o,dict) or set(o)!={"id","answer"} or not isinstance(o["id"],str) or o["id"] in found or len(canonical(o["answer"]))>8192:
            raise ValueError("Invalid output")
        found[o["id"]]=o["answer"]
    if set(found)!={r["id"] for r in rows}:raise ValueError("Unexpected task IDs")
    stats={}
    for r in rows:
        d=stats.setdefault(r["domain"],{"total":0,"correct":0})
        d["total"]+=1
        d["correct"]+=int(accepts(r["family"],r["problem"],found[r["id"]]))
    return {"split":split,"domains":stats,"total":len(rows),"correct":sum(x["correct"] for x in stats.values()),
            "outputs_sha256":digest(outputs),"independent_execution_verified":False,"general_reasoning_certified":False}

def export(destination):
    destination=Path(destination)
    if destination.exists():raise FileExistsError(destination)
    destination.parent.mkdir(parents=True,exist_ok=True)
    splits=generate();manifest=validate(splits);hashes={}
    with tempfile.TemporaryDirectory(dir=destination.parent,prefix=".deep-") as temp:
        stage=Path(temp)/"dataset";stage.mkdir()
        def write(name,rows):
            raw="".join(canonical(r)+"\n" for r in rows).encode()
            (stage/name).write_bytes(raw);hashes[name]=hashlib.sha256(raw).hexdigest()
        for split,rows in splits.items():
            prompts=[{k:r[k] for k in ("id","domain","family","language","prompt")} for r in rows]
            if split=="train":write("train.jsonl",[p|{"completion":canonical(r["answer"])} for p,r in zip(prompts,rows)])
            else:
                write(split+".jsonl",prompts)
                write(split+"_keys.jsonl",[{"id":r["id"],"answer":r["answer"]} for r in rows])
        manifest["files_sha256"]=hashes
        (stage/"manifest.json").write_text(json.dumps(manifest,indent=2),encoding="utf-8")
        stage.rename(destination)
    return manifest

def main():
    p=argparse.ArgumentParser(description=__doc__)
    sub=p.add_subparsers(dest="action",required=True)
    sub.add_parser("export").add_argument("destination",type=Path)
    g=sub.add_parser("grade");g.add_argument("split",choices=("validation","transfer"));g.add_argument("outputs",type=Path)
    a=p.parse_args()
    if a.action=="export":result=export(a.destination)
    else:
        with a.outputs.open("rb") as f:raw=f.read(2*1024*1024+1)
        if len(raw)>2*1024*1024:p.error("Output exceeds limit")
        result=grade(a.split,json.loads(raw))
    print(json.dumps(result,ensure_ascii=False,indent=2))

if __name__=="__main__":
    main()
