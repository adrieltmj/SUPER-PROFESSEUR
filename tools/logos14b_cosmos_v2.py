"""COSMOS V2: exact synthetic physics curriculum, SI dimensions and assumptions.
No training or external data. Holdout families are excluded from training.
"""
import argparse
from dataclasses import dataclass
from fractions import Fraction as F
import hashlib
import json
from pathlib import Path
import random

# Exponents of kg, m, s, A, K; all numeric inputs use SI.
U={"1":(0,0,0,0,0),"kg":(1,0,0,0,0),"m":(0,1,0,0,0),
   "s":(0,0,1,0,0),"m/s":(0,1,-1,0,0),"m/s²":(0,1,-2,0,0),
   "J":(1,2,-2,0,0),"Pa":(1,-1,-2,0,0),"kg/m³":(1,-3,0,0,0),
   "W":(1,2,-3,0,0),"V":(1,2,-3,-1,0),"A":(0,0,0,1,0),
   "Hz":(0,0,-1,0,0),"K":(0,0,0,0,1),"J/(kg K)":(0,2,-2,0,-1),
   "N/m":(1,0,-2,0,0),"N":(1,1,-2,0,0),"Ω":(1,2,-3,-2,0),
   "m³":(0,3,0,0,0),"kg m/s":(1,1,-1,0,0)}

@dataclass(frozen=True)
class Q:
    v:F
    d:tuple
    def __add__(self,o):
        if self.d!=o.d: raise ValueError("incompatible dimensions")
        return Q(self.v+o.v,self.d)
    def __mul__(self,o):
        return Q(self.v*o.v,tuple(a+b for a,b in zip(self.d,o.d)))
    def __truediv__(self,o):
        return Q(self.v/o.v,tuple(a-b for a,b in zip(self.d,o.d)))
    def __pow__(self,p):
        return Q(self.v**p,tuple(a*p for a in self.d))

def q(v,u="1"):
    return Q(F(v),U[u])

TRAIN=("kinematics","kinetic_energy","hydrostatic","electric_power","wave","calorimetry","spring","momentum")
HOLDOUT=("inelastic_collision","parallel_resistors","buoyancy","thermal_balance")

def make(f,a,b,c):
    if f=="kinematics":
        prompt=f"Un mobile part du repos avec une accélération constante de {a} m/s² durant {b} s. Quel déplacement parcourt-il en m ?"
        assumptions="Accélération rectiligne constante; vitesse initiale nulle."
        z=q(a,"m/s²")*q(b,"s")**2/q(2); unit="m"; formula="d = a t²/2"
        ok=2*z.v==a*b*b
    elif f=="kinetic_energy":
        prompt=f"Un corps de masse {a} kg se déplace à {b} m/s. Calcule son énergie cinétique en J."
        assumptions="Mécanique classique, vitesse non relativiste."
        z=q(a,"kg")*q(b,"m/s")**2/q(2); unit="J"; formula="E = m v²/2"
        ok=2*z.v==a*b*b
    elif f=="hydrostatic":
        rho=900+a; h=b
        prompt=f"Un liquide immobile de masse volumique {rho} kg/m³ présente une profondeur de {h} m. Avec g=9,81 m/s², calcule la surpression en Pa."
        assumptions="Masse volumique et gravité constantes; pression relative à la surface."
        z=q(rho,"kg/m³")*q(F(981,100),"m/s²")*q(h,"m"); unit="Pa"; formula="Δp = ρ g h"
        ok=z.v*100==rho*981*h
    elif f=="electric_power":
        prompt=f"Un dipôle résistif reçoit {a} V et {b} A en régime continu. Quelle puissance absorbe-t-il en W ?"
        assumptions="Régime continu, convention récepteur."
        z=q(a,"V")*q(b,"A"); unit="W"; formula="P = U I"
        ok=z.v/b==a
    elif f=="wave":
        prompt=f"Une onde progressive a une fréquence de {a} Hz et une longueur d'onde de {b} m. Calcule sa vitesse de phase en m/s."
        assumptions="Onde périodique; vitesse de phase."
        z=q(a,"Hz")*q(b,"m"); unit="m/s"; formula="v = f λ"
        ok=z.v/a==b
    elif f=="calorimetry":
        cp=400+c
        prompt=f"Un solide de {a} kg, de capacité thermique massique {cp} J/(kg K), s'échauffe de {b} K. Calcule la chaleur reçue en J."
        assumptions="Capacité thermique constante, aucun changement de phase."
        z=q(a,"kg")*q(cp,"J/(kg K)")*q(b,"K"); unit="J"; formula="Q = m c ΔT"
        ok=z.v/(a*b)==cp
    elif f=="spring":
        x=F(b,100)
        prompt=f"Un ressort de raideur {a} N/m est allongé de {x} m. Calcule son énergie potentielle élastique en J."
        assumptions="Ressort idéal linéaire; énergie nulle à l'équilibre."
        z=q(a,"N/m")*q(x,"m")**2/q(2); unit="J"; formula="E = k x²/2"
        ok=2*z.v==a*x*x
    elif f=="momentum":
        prompt=f"Un objet de {a} kg se déplace dans le sens positif à {b} m/s. Calcule sa quantité de mouvement en kg m/s."
        assumptions="Mécanique classique, référentiel inertiel."
        z=q(a,"kg")*q(b,"m/s"); unit="kg m/s"; formula="p = m v"
        ok=z.v/a==b
    elif f=="inelastic_collision":
        prompt=f"Deux chariots de {a} kg et {b} kg se heurtent puis restent solidaires. Le premier avance à {c} m/s, le second est immobile. Quelle vitesse finale en m/s ?"
        assumptions="Choc parfaitement inélastique; impulsion externe négligeable."
        z=(q(a,"kg")*q(c,"m/s"))/(q(a,"kg")+q(b,"kg")); unit="m/s"; formula="v = m1 v1/(m1+m2)"
        ok=z.v*(a+b)==a*c
    elif f=="parallel_resistors":
        prompt=f"Deux résistances idéales de {a} Ω et {b} Ω sont branchées en parallèle. Calcule leur résistance équivalente en Ω."
        assumptions="Résistances positives, linéaires, fils idéaux."
        z=q(a,"Ω")*q(b,"Ω")/(q(a,"Ω")+q(b,"Ω")); unit="Ω"; formula="R = R1 R2/(R1+R2)"
        ok=1/z.v==F(1,a)+F(1,b) and z.v<min(a,b)
    elif f=="buoyancy":
        rho=1000+a; vol=F(b,1000)
        prompt=f"Un objet déplace {vol} m³ d'un liquide de masse volumique {rho} kg/m³. Pour g=9,81 m/s², calcule la poussée d'Archimède en N."
        assumptions="Fluide au repos, homogène; volume déplacé connu."
        z=q(rho,"kg/m³")*q(vol,"m³")*q(F(981,100),"m/s²"); unit="N"; formula="F = ρ V g"
        ok=z.v*100==rho*vol*981
    elif f=="thermal_balance":
        cold=280+c%20; hot=330+c%20
        prompt=f"On mélange {a} kg d'eau à {cold} K et {b} kg d'eau à {hot} K. Calcule la température finale en K."
        assumptions="Système isolé, même capacité thermique massique constante, sans changement de phase."
        z=(q(a,"kg")*q(cold,"K")+q(b,"kg")*q(hot,"K"))/(q(a,"kg")+q(b,"kg")); unit="K"; formula="Tf = (m1 T1 + m2 T2)/(m1+m2)"
        ok=a*(z.v-cold)==b*(hot-z.v) and cold<z.v<hot
    else: raise ValueError(f)
    if not ok or z.d!=U[unit]: raise ValueError("failed physical check")
    return dict(family=f,prompt=prompt+" Justifie le modèle, la formule et l'unité.",
        answer=f"{assumptions} {formula}. Résultat exact : {z.v} {unit}.",
        assumptions=assumptions,formula=formula,expected=str(z.v),unit=unit,dimension=list(z.d))

def generate(seed=1405):
    rng=random.Random(seed); seen=set(); rows=[]
    for split,forms,count,lo,hi in (("train",TRAIN,60,2,40),("validation",TRAIN,15,41,75),("holdout",HOLDOUT,25,76,110)):
        for f in forms:
            n=0
            for _ in range(10000):
                a,b,c=[rng.randrange(lo,hi) for i in range(3)]
                row=make(f,a,b,c)
                key=hashlib.sha256(row["prompt"].encode()).hexdigest()
                if key in seen: continue
                seen.add(key); row.update(split=split,id=key); rows.append(row); n+=1
                if n==count: break
            if n!=count: raise RuntimeError("insufficient unique prompts")
    rng.shuffle(rows)
    if len(rows)!=700 or len(seen)!=700 or set(TRAIN)&set(HOLDOUT):
        raise ValueError("split integrity")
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
