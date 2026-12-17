"""GENESIS V2: synthetic proof and hypothesis reasoning, not a formal proof assistant.
Exact checks on algebraic obligations and counterexamples. No GPU or training.
"""
import argparse
from fractions import Fraction as F
import hashlib
import json
from pathlib import Path
import random
import sympy as s

X,N=s.symbols("x n", real=True)
TRAIN=("induction_sum","square_identity","divisibility","inequality",
       "counterexample","finite_evidence","model_falsification","underdetermination")
HOLDOUT=("geometric_induction","converse_false","confounding","boundary_condition")

def make(f,a,b,c):
    x,n=X,N
    if f=="induction_sum":
        S=a*n*(n+1)/2+b*n
        assert S.subs(n,0)==0 and s.expand(S.subs(n,n+1)-S-(a*(n+1)+b))==0
        q=f"Prouve par récurrence que la somme de ({a}k+{b}) pour k=1 à n vaut {S}, pour tout entier n>=0."
        answer=f"Initialisation n=0 : somme vide et expression nulles. Si S(n)={S}, on ajoute {a}(n+1)+{b}. La différence S(n+1)-S(n) vaut exactement ce terme. Récurrence conclue."
        verdict="proved"; check="base and symbolic induction step"
    elif f=="square_identity":
        left=(a*x+b)**2-(a*x-b)**2; right=4*a*b*x
        assert s.expand(left-right)==0
        q=f"Démontre pour tout réel x : ({a}x+{b})²-({a}x-{b})²={4*a*b}x."
        answer=f"Utilise A²-B²=(A-B)(A+B). Les facteurs valent {2*b} et {2*a}x, donc leur produit vaut {4*a*b}x."
        verdict="proved"; check="symbolic polynomial identity"
    elif f=="divisibility":
        p=(a*n+b)**2-b*b
        quotient=n*(a*n+2*b)
        assert s.expand(p-a*quotient)==0
        q=f"Prouve que ({a}n+{b})²-{b*b} est divisible par {a} pour tout entier n."
        answer=f"En développant, on obtient {a}n({a}n+{2*b}). Le quotient n({a}n+{2*b}) est entier; divisibilité démontrée."
        verdict="proved"; check="integer polynomial factorization"
    elif f=="inequality":
        p=(a*x-b)**2+c
        assert s.expand(p-c-(a*x-b)**2)==0 and a!=0
        assert p.subs(x,s.Rational(b,a))==c
        q=f"Démontre que {s.expand(p)} >= {c} pour tout réel x, et trouve le cas d'égalité."
        answer=f"On réécrit le membre gauche comme ({a}x-{b})²+{c}. Un carré réel est positif ou nul; égalité exactement pour x={F(b,a)}."
        verdict="proved"; check="symbolic square and equality witness"
    elif f=="counterexample":
        # x+y>0 does not imply xy>0; both values nonzero.
        u,v=-a,a+b
        assert u+v>0 and u*v<0
        q=f"Un élève affirme que pour tous réels x,y avec x+y={b}>0, on a xy>0. Réfute ou démontre."
        answer=f"Contre-exemple : x={u}, y={v}. Leur somme est {b}, leur produit {u*v}<0. La proposition universelle est fausse."
        verdict="refuted"; check="exact counterexample"
    elif f=="finite_evidence":
        # A polynomial that agrees at every sampled input and differs at the next.
        samples=list(range(1,a%5+4)); t=samples[-1]+1
        p=b*x+c; alt=p+s.prod(x-i for i in samples)
        assert all(p.subs(x,i)==alt.subs(x,i) for i in samples) and p.subs(x,t)!=alt.subs(x,t)
        q=f"On observe y={b}x+{c} aux points x={samples}. Cela prouve-t-il que cette loi est vraie pour tout réel x ?"
        answer=f"Non. Le polynôme {p}+({s.prod(x-i for i in samples)}) coïncide sur tous ces points, mais diffère en x={t}. Un accord fini ne démontre pas une loi universelle."
        verdict="insufficient"; check="exact interpolation countermodel"
    elif f=="model_falsification":
        # Non-overlapping exact intervals of prediction and observation.
        predicted=a*b; err=F(c,10); measured=F(predicted)+3*err
        assert measured-err>predicted+err
        q=f"Un modèle prédit {predicted} ± {err} N; la mesure donne {measured} ± {err} N. Ces bornes sont garanties et les conditions du modèle satisfaites. Les intervalles sont-ils compatibles ?"
        answer=f"Prédiction [{predicted-err}, {predicted+err}], mesure [{measured-err}, {measured+err}]. Ils sont disjoints. Le modèle sous ces hypothèses et ces bornes est incompatible avec la mesure; vérifier ensuite la calibration et les hypothèses."
        verdict="incompatible"; check="exact interval disjointness"
    elif f=="underdetermination":
        # Single observation, two distinct affine models.
        p=a*x+b; alt=(a+c)*x+b-c
        assert p.subs(x,1)==alt.subs(x,1) and p.subs(x,2)!=alt.subs(x,2)
        q=f"Une mesure exacte à x=1 donne y={a+b}. Elle doit suivre une loi affine. Peut-on déterminer uniquement la pente ?"
        answer=f"Non : y={p} et y={s.expand(alt)} donnent tous deux {a+b} à x=1, mais divergent à x=2. Il faut au moins une autre abscisse distincte."
        verdict="insufficient"; check="two exact affine models"
    elif f=="geometric_induction":
        r=a; A=b
        z=s.symbols("z"); assert r>1 and s.expand(A*(r*z-1)-A*(z-1)-A*z*(r-1))==0
        q=f"Prouve pour tout entier n>=0 que la somme de {A}*{r}^k de k=0 à n-1 vaut {A}({r}^n-1)/({r}-1)."
        answer=f"À n=0 les deux valeurs sont nulles. La différence entre le membre droit à n+1 et à n est {A}*{r}^n, exactement le terme ajouté. La récurrence établit l'identité."
        verdict="proved"; check="geometric induction factor identity"
    elif f=="converse_false":
                # if divisible by b then multiplied by a is divisible by b; converse may fail.
        # choose composite b'=a*b and witness b, not a*b.
        m=a*b; u=b
        assert (a*u)%m==0 and u%m!=0
        q=f"Si un entier x est divisible par {m}, alors {a}x l'est aussi. La réciproque est-elle vraie ?"
        answer=f"Non : x={u} n'est pas divisible par {m}, mais {a}x={a*u} l'est."
        verdict="refuted"; check="exact converse counterexample"
    elif f=="confounding":
        # Identical observed treatment/outcome pairs under two causal mechanisms.
        q=f"Dans une étude observationnelle, {a} sujets traités ont tous un résultat {b+c}, et {a} non traités ont tous un résultat {b}. Le traitement est-il nécessairement causal ?"
        assert c>0 and all(b+c*t==b+c*z for t,z in [(0,0),(1,1)]) and b!=b+c
        answer=f"Non. Modèle 1 : le traitement ajoute {c}. Modèle 2 : un facteur préexistant Z binaire détermine le traitement T=Z et le résultat Y={b}+{c}Z; T n'a aucun effet direct. Les observations sont identiques. Une comparaison contrôlée ou des hypothèses d'identification sont nécessaires."
        verdict="insufficient"; check="observational equivalence of two models"
    elif f=="boundary_condition":
        q=f"Une loi f(x)=(x²-{a*a})/(x-{a}) est-elle définie en x={a} après simplification en x+{a} ? Justifie."
        assert s.expand((x-a)*(x+a)-(x*x-a*a))==0 and (x-a).subs(x,a)==0
        answer=f"Non, l'expression initiale a un dénominateur nul en {a}. La simplification vaut seulement pour x différent de {a}. La limite est {2*a}, et on peut définir un prolongement continu, sans changer rétroactivement le domaine initial."
        verdict="refuted"; check="symbolic cancellation and excluded point"
    else: raise ValueError(f)
    return dict(family=f,prompt=q,answer=answer,verdict=verdict,check=check)

def generate(seed=1406):
    rng=random.Random(seed); rows=[]; seen=set()
    for split,forms,count,lo,hi in (("train",TRAIN,60,2,90),("validation",TRAIN,15,100,180),("holdout",HOLDOUT,25,200,300)):
        for f in forms:
            n=0
            for _ in range(10000):
                a,b,c=[rng.randrange(lo,hi) for i in range(3)]
                row=make(f,a,b,c); key=hashlib.sha256(row["prompt"].encode()).hexdigest()
                if key in seen: continue
                seen.add(key); row.update(split=split,id=key); rows.append(row); n+=1
                if n==count: break
            if n!=count: raise RuntimeError("not enough unique prompts")
    rng.shuffle(rows)
    assert len(rows)==700 and len(seen)==700 and not set(TRAIN)&set(HOLDOUT)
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
