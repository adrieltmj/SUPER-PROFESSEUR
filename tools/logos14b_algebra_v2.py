"""LOGOS 14B V2: deterministic, exact algebra corpus (no GPU or training).
Generate locally into a new directory. The holdout uses unseen equation forms.
Synthetic holdout is NOT an independent scientific qualification.
"""
import argparse
import hashlib
import json
import random
from fractions import Fraction as F
from pathlib import Path

TRAIN_FORMS = ("linear", "both_sides", "fractional", "negative", "quadratic", "system")
HOLDOUT_FORMS = ("nested", "rational_sides")

def make(form, a, b, c, d):
    # Each row represents an equation through exact coefficients/residuals.
    if form == "linear":
        r = a*c+b
        q, sol = f"{a}x + ({b}) = {r}", [F(c)]
        why = f"x = ({r} - ({b}))/{a} = {c}"
        checks = [a*sol[0]+b-r]
    elif form == "both_sides":
        r = (a+d)*c+b-a*c
        q, sol = f"{a+d}x + ({b}) = {a}x + ({r})", [F(c)]
        why = f"{d}x = {r-b}; x = {c}"
        checks = [(a+d)*sol[0]+b-a*sol[0]-r]
    elif form == "fractional":
        x = F(c,d)
        r = a*x+b
        q, sol = f"{a}x + ({b}) = {r}", [x]
        why = f"x = ({r} - ({b}))/{a} = {x}"
        checks = [a*sol[0]+b-r]
    elif form == "negative":
        x = -c
        r = -a*x+b
        q, sol = f"-{a}x + ({b}) = {r}", [F(x)]
        why = f"x = ({r} - ({b}))/(-{a}) = {x}"
        checks = [-a*sol[0]+b-r]
    elif form == "quadratic":
        # Distinct roots, leading coefficient 1.
        u,v = -c,d
        s,p = -(u+v),u*v
        q, sol = f"x² + ({s})x + ({p}) = 0", sorted([F(u),F(v)])
        why = f"(x - ({u}))(x - ({v})) = 0; x = {u} ou {v}"
        checks = [x*x+s*x+p for x in sol]
    elif form == "system":
        x,y = F(c),F(-d)
        r,s = a*x+b*y, x+y
        q, sol = f"{a}x + ({b})y = {r} ; x + y = {s}", [x,y]
        assert a != b
        why = f"y = {s} - x; ({a-b})x = {r-b*s}; x = {x}; y = {y}"
        checks = [a*sol[0]+b*sol[1]-r, sum(sol)-s]
    elif form == "nested":
        r = a*(b*c+d)
        q, sol = f"{a}({b}x + ({d})) = {r}", [F(c)]
        why = f"{b}x = {r//a-d}; x = {c}"
        checks = [a*(b*sol[0]+d)-r]
    elif form == "rational_sides":
        r = F(c+b,a)-F(c-d,a+1)
        q, sol = f"(x + ({b}))/{a} - (x - ({d}))/{a+1} = {r}", [F(c)]
        why = f"x = {a*(a+1)*r-(a+1)*b-a*d}"
        checks = [(sol[0]+b)/a-(sol[0]-d)/(a+1)-r]
    else:
        raise ValueError(form)
    if any(checks):
        raise ValueError("nonzero exact residual")
    values = [str(v) for v in sol]
    return {"family":form,"prompt":"Résous sur les réels : "+q+". Justifie puis vérifie par substitution.",
            "answer":why+". Vérification : résidu nul. Solution : "+", ".join(values),
            "solutions":values,"residuals":[str(v) for v in checks]}

def generate(seed=1402):
    rng=random.Random(seed)
    seen=set()
    rows=[]
    groups=(("train",TRAIN_FORMS,80,2,60),("validation",TRAIN_FORMS,20,100,160),
            ("holdout",HOLDOUT_FORMS,40,200,260))
    for split, forms, count, lo, hi in groups:
        for form in forms:
            n=0
            while n<count:
                a,b,c,d=[rng.randrange(lo,hi) for _ in range(4)]
                if a==b: continue
                row=make(form,a,b,c,d)
                key=hashlib.sha256(row["prompt"].encode()).hexdigest()
                if key in seen: continue
                seen.add(key)
                row.update(split=split,id=key)
                rows.append(row)
                n+=1
    rng.shuffle(rows)
    return rows

def serialize(rows):
    return "".join(json.dumps(r,ensure_ascii=False,sort_keys=True)+"\n" for r in rows).encode()

def main():
    p=argparse.ArgumentParser()
    p.add_argument("out",type=Path)
    args=p.parse_args()
    rows=generate()
    assert len(rows)==680 and len({r["id"] for r in rows})==680
    assert serialize(rows)==serialize(generate())
    args.out.mkdir(parents=True,exist_ok=False)
    manifest={}
    for split in ("train","validation","holdout"):
        subset=[r for r in rows if r["split"]==split]
        data=serialize(subset)
        (args.out/(split+".jsonl")).write_bytes(data)
        manifest[split]={"count":len(subset),"sha256":hashlib.sha256(data).hexdigest(),
                         "families":sorted({r["family"] for r in subset})}
    (args.out/"manifest.json").write_text(json.dumps(manifest,indent=2),encoding="utf-8")
    print(json.dumps(manifest,indent=2))

if __name__=="__main__":
    main()
