"""ATHENA V2: synthetic error-correction pairs, not a live self-training loop.
The pilot informs error categories only; its test questions are not reused.
Generates exact, reproducible train/validation/held-out family partitions.
"""
import argparse
from fractions import Fraction as F
import hashlib
import json
from pathlib import Path
import random
import re

TRAIN=("equation_sign","equation_division","ohm","format_only","dimensions","finite_evidence")
HOLDOUT=("equation_both_sides","mean_denominator")

def item(f,a,b,c):
    # Inputs are positive integers; solutions and deliberately wrong values are exact.
    kind="numeric"
    if f=="equation_sign":
        rhs=a*c+b
        p=f"Résous {a}x+{b}={rhs} sur R."
        bad=F(rhs+b,a); good=F(c)
        assert a*good+b==rhs and a*bad+b!=rhs
        wrong=f"x=({rhs}+{b})/{a}={bad}"
        fix=f"Il faut soustraire {b} des deux membres, puis diviser par {a}. x={good}. Vérification : {a}×{good}+{b}={rhs}."
    elif f=="equation_division":
        rhs=a*c+b
        p=f"Trouve x si {rhs}={b}+{a}x."
        bad=F(rhs-b); good=F(c)
        assert a*good+b==rhs and a*bad+b!=rhs
        wrong=f"x={rhs}-{b}={bad}"
        fix=f"La soustraction donne {a}x={rhs-b}, pas x. Divise par {a} : x={good}. Par substitution, {a}×{good}+{b}={rhs}."
    elif f=="ohm":
        p=f"Un résistor de {a} Ω est parcouru par {b} A. Donne sa tension en V."
        bad=F(a,b); good=F(a*b)
        assert bad!=good and good/a==b
        wrong=f"U=R/I={bad} V."
        fix=f"La loi d'Ohm impose U=RI, donc U={a}×{b}={good} V. Contrôle : U/R={b} A."
    elif f=="format_only":
        p=f"Calcule {a}×{b}+{c}. Écris uniquement un entier décimal, sans ponctuation."
        good=F(a*b+c); bad=good; kind="format"
        wrong=f"{good}."
        assert re.fullmatch(r"[0-9]+",str(good)) and not re.fullmatch(r"[0-9]+",wrong)
        fix=str(good)
    elif f=="dimensions":
        p=f"Un mobile parcourt {a*b} m en {a} s à vitesse constante. Calcule sa vitesse en m/s."
        good=F(b); bad=good; kind="unit"
        wrong=f"{good} m/s²"
        assert F(a*b,a)==good and (0,1,-1)!=(0,1,-2)
        fix=f"Le nombre est correct, mais m/s² est une unité d'accélération. v=d/t={a*b}/{a}={good} m/s."
    elif f=="finite_evidence":
        p=f"Une loi supposée y={a}x+{b} coïncide avec des mesures exactes en x=0 et x={c}. Est-elle prouvée pour tout x réel ?"
        kind="logic"; good="non"; bad="oui"
        # Countermodel g(x)=a*x+b+x*(x-c) agrees at both observations.
        g=lambda x:a*x+b+x*(x-c)
        h=lambda x:a*x+b
        assert all(g(x)==h(x) for x in (0,c)) and g(c+1)!=h(c+1)
        wrong="Oui, deux mesures exactes prouvent cette loi universelle."
        fix=f"Non. g(x)={a}x+{b}+x(x-{c}) concorde aux deux points mais diffère de la loi en x={c+1}. Les données ne suffisent pas."
    elif f=="equation_both_sides":
        rhs=b+a*c
        p=f"Détermine x dans ({a+b})x+{b}={b}x+{rhs}."
        good=F(c); bad=F(rhs-b,a+b)
        assert (a+b)*good+b==b*good+rhs and (a+b)*bad+b!=b*bad+rhs
        wrong=f"x=({rhs}-{b})/({a+b})={bad}"
        fix=f"Il faut aussi soustraire {b}x aux deux membres. {a}x={rhs-b}; x={good}. Les deux membres valent {b*good+rhs}."
    elif f=="mean_denominator":
        vals=(a,a+b,a+b+c); total=sum(vals)
        p=f"Calcule la moyenne arithmétique des trois valeurs {vals[0]}, {vals[1]}, {vals[2]}."
        good=F(total,3); bad=F(total,2)
        assert 3*good==total and 3*bad!=total
        wrong=f"Moyenne={total}/2={bad}"
        fix=f"Il y a trois valeurs, pas deux. La moyenne vaut ({vals[0]}+{vals[1]}+{vals[2]})/3={good}."
    else: raise ValueError(f)
    if kind in ("numeric","logic") and bad==good: raise ValueError("not an error")
    # The rejected answer is input to the correction task, not the SFT target.
    return dict(family=f,kind=kind,problem=p,rejected=wrong,answer=fix,
        prompt=p+"\nRéponse proposée : "+wrong+"\nCorrige cette réponse en respectant la consigne.",
        expected=str(good),rejected_value=str(bad))

def generate(seed=1407):
    rng=random.Random(seed); seen=set(); rows=[]
    for split,forms,count,lo,hi in (("train",TRAIN,80,300,380),
        ("validation",TRAIN,20,400,480),("holdout",HOLDOUT,40,500,580)):
        for f in forms:
            n=0
            for _ in range(10000):
                row=item(f,*[rng.randrange(lo,hi) for i in range(3)])
                # Prevent duplicates even when the proposed answer is worded differently.
                key=hashlib.sha256(row["problem"].encode()).hexdigest()
                if key in seen: continue
                seen.add(key); row.update(split=split,id=key); rows.append(row); n+=1
                if n==count: break
            if n!=count: raise RuntimeError("insufficient unique examples")
    rng.shuffle(rows)
    if len(rows)!=680 or len(seen)!=680 or set(TRAIN)&set(HOLDOUT):
        raise ValueError("split integrity")
    return rows

def main():
    p=argparse.ArgumentParser(); p.add_argument("out",type=Path); args=p.parse_args()
    rows=generate(); args.out.mkdir(parents=True,exist_ok=False); manifest={}
    for split in ("train","validation","holdout"):
        group=[r for r in rows if r["split"]==split]
        data="".join(json.dumps(r,ensure_ascii=False,sort_keys=True)+"\n" for r in group).encode()
        (args.out/(split+".jsonl")).write_bytes(data)
        manifest[split]={"count":len(group),"sha256":hashlib.sha256(data).hexdigest(),
                         "families":sorted({r["family"] for r in group})}
    (args.out/"manifest.json").write_text(json.dumps(manifest,indent=2),encoding="utf-8")
    print(json.dumps(manifest,indent=2))
if __name__=="__main__": main()
