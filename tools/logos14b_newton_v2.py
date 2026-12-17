"""NEWTON V2: reproducible synthetic mathematical problems, exact answers.
No model training. Holdout forms are excluded from training and validation.
Requires SymPy for verification and generation.
"""
import argparse
import hashlib
import json
import random
from pathlib import Path
from fractions import Fraction
from math import comb
import sympy as s

X,T=s.symbols("x t", real=True)
TRAIN=("derivative","integral","limit","determinant","linear_system","binomial","ode","series")
HOLDOUT=("product_derivative","integration_by_parts","bayes","ode_forced")

def make(f,a,b,c):
    x,t=X,T
    if f=="derivative":
        p=a*x**3-b*x**2+c*x
        ans=3*a*x**2-2*b*x+c
        assert s.expand(s.diff(p,x)-ans)==0
        q=f"Calcule la dérivée de f(x) = {p}."
        why=f"Applique la règle des puissances terme par terme : {ans}."
    elif f=="integral":
        p=a*x**2+b*x+c
        ans=s.Rational(a*b**3,3)+s.Rational(b**3,2)+b*c
        assert s.integrate(p,(x,0,b))==ans
        q=f"Calcule l'intégrale de {p} entre 0 et {b}."
        why=f"Primitive : {s.integrate(p,x)} ; évalue aux deux bornes : {ans}."
    elif f=="limit":
        p=(x**2-a*a)/(x-a)
        ans=s.Integer(2*a)
        assert s.limit(p,x,a)==ans
        q=f"Calcule la limite de ({x**2-a*a})/(x-{a}) lorsque x tend vers {a}."
        why=f"Pour x différent de {a}, simplifie en x+{a}, donc {ans}."
    elif f=="determinant":
        mat=s.Matrix([[a,b],[c,a+b]])
        ans=a*(a+b)-b*c
        assert mat.det()==ans
        q=f"Calcule le déterminant de la matrice {mat.tolist()}."
        why=f"Utilise ad-bc : {a}*{a+b}-{b}*{c} = {ans}."
    elif f=="linear_system":
        mat=s.Matrix([[a,1],[1,b]])
        v=s.Matrix([c,-a]); rhs=mat*v
        ans=tuple(v)
        assert tuple(mat.inv()*rhs)==ans and mat.det()!=0
        q=f"Résous le système {a}x+y={rhs[0]}, x+{b}y={rhs[1]}."
        why=f"Déterminant {mat.det()} non nul ; élimination de y puis substitution : x={c}, y={-a}."
    elif f=="binomial":
        n=5+a%9; k=1+b%(n-1); p=s.Rational(1+c%8,10)
        ans=s.Rational(comb(n,k))*p**k*(1-p)**(n-k)
        from sympy.stats import Binomial, density
        assert s.simplify(density(Binomial("B",n,p))(k)-ans)==0
        q=f"Pour X binomiale de paramètres n={n}, p={p}, calcule P(X={k})."
        why=f"C({n},{k}) * ({p})^{k} * (1-{p})^{n-k} = {ans}."
    elif f=="ode":
        ans=c*s.exp(-a*t)
        assert s.diff(ans,t)+a*ans==0 and ans.subs(t,0)==c
        q=f"Résous y'(t)=-{a}y(t), y(0)={c}."
        why=f"La solution générale est C exp(-{a}t), puis C={c} : {ans}."
    elif f=="series":
        r=s.Rational(1,a); ans=s.Rational(b*a,a-1)
        n=s.symbols("n",integer=True,nonnegative=True)
        assert abs(r)<1 and s.simplify(ans*(1-r)-b)==0
        q=f"Calcule la somme de la série géométrique de premier terme {b}, raison {r}, à partir de n=0."
        why=f"|r|<1 ; somme b/(1-r) = {ans}."
    elif f=="product_derivative":
        p=(a*x+b)*s.exp(c*x); ans=(a+c*(a*x+b))*s.exp(c*x)
        assert s.simplify(s.diff(p,x)-ans)==0
        q=f"Dérive f(x)=({a}x+{b})exp({c}x)."
        why=f"Règle du produit : {ans}."
    elif f=="integration_by_parts":
        p=x*s.exp(a*x); ans=(s.Rational(1,a)*x-s.Rational(1,a*a))*s.exp(a*x)
        assert s.simplify(s.diff(ans,x)-p)==0
        q=f"Trouve une primitive de x exp({a}x)."
        why=f"Intégration par parties avec u=x et dv=exp({a}x)dx : {ans} + C."
    elif f=="bayes":
        p=s.Rational(1+a%8,10); u=s.Rational(1+b%8,10); v=s.Rational(1+c%8,10)
        ans=p*u/(p*u+(1-p)*v)
        assert 0<ans<1 and s.simplify(ans*(p*u+(1-p)*v)-p*u)==0
        q=f"P(A)={p}, P(B|A)={u}, P(B|non A)={v}. Calcule P(A|B)."
        why=f"Théorème de Bayes et probabilité totale : {ans}."
    elif f=="ode_forced":
        ans=s.Rational(b,a)+(c-s.Rational(b,a))*s.exp(-a*t)
        assert s.simplify(s.diff(ans,t)+a*ans-b)==0 and ans.subs(t,0)==c
        q=f"Résous y'+{a}y={b}, y(0)={c}."
        why=f"Solution particulière {s.Rational(b,a)}, homogène C exp(-{a}t), puis condition initiale : {ans}."
    else: raise ValueError(f)
    return dict(family=f,prompt=q+" Justifie ton résultat.",answer=why,expected=str(ans))

def generate(seed=1404):
    rng=random.Random(seed); seen=set(); rows=[]
    for split,forms,count,lo,hi in (("train",TRAIN,60,2,90),("validation",TRAIN,15,100,180),("holdout",HOLDOUT,25,200,300)):
        for f in forms:
            n=0
            for _ in range(10000):
                a,b,c=[rng.randrange(lo,hi) for i in range(3)]
                row=make(f,a,b,c)
                key=hashlib.sha256(row["prompt"].encode()).hexdigest()
                if key in seen: continue
                seen.add(key); row.update(split=split,id=key); rows.append(row); n+=1
                if n==count: break
            if n!=count: raise RuntimeError("not enough unique prompts")
    rng.shuffle(rows)
    assert len(rows)==700 and len(seen)==700
    assert not set(TRAIN)&set(HOLDOUT)
    return rows

def main():
    p=argparse.ArgumentParser(); p.add_argument("out",type=Path); args=p.parse_args()
    rows=generate(); args.out.mkdir(parents=True,exist_ok=False); manifest={}
    for split in ("train","validation","holdout"):
        group=[r for r in rows if r["split"]==split]
        data="".join(json.dumps(r,ensure_ascii=False,sort_keys=True)+"\n" for r in group).encode()
        (args.out/(split+".jsonl")).write_bytes(data)
        manifest[split]={"count":len(group),"sha256":hashlib.sha256(data).hexdigest(),"families":sorted({r["family"] for r in group})}
    (args.out/"manifest.json").write_text(json.dumps(manifest,indent=2),encoding="utf-8")
    print(json.dumps(manifest,indent=2))
if __name__=="__main__": main()
