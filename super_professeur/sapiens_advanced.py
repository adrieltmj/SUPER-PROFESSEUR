"""Bilingual multi-step scientific tasks; exact targets and explicit assumptions."""
import argparse
from collections import Counter
from fractions import Fraction as F
import hashlib
import json
from pathlib import Path
import random
import tempfile
from .science import canonical,digest
from .math_tools import rational

VERSION="advanced-stem-v1"
SEED=20261216

def step(key,value,unit,formula):
    return {"key":key,"answer":str(F(value)),"unit":unit,"formula":formula}

def task(family,a,b,c,lang):
    # All tasks are bounded idealized models, not experimental or design certification.
    if family=="linear_system":
        p,q=a+b,c*a+b
        fr=f"Résous x+y={p}, {c}x+y={q}. Donne la différence des membres droits, x, puis y."
        en=f"Solve x+y={p}, {c}x+y={q}. Give the difference of right sides, x, then y."
        d=q-p;x=F(d,c-1);y=p-x
        s=[step("difference",d,"1","q-p"),step("x",x,"1","difference/(c-1)"),step("y",y,"1","p-x")]
        ok=x+y==p and c*x+y==q
    elif family=="sequence":
        fr=f"Suite arithmétique : premier terme {a}, raison {b}, {c} termes. Calcule le dernier terme et la somme."
        en=f"Arithmetic sequence: first term {a}, difference {b}, {c} terms. Find the last term and sum."
        last=a+(c-1)*b;total=F(c*(a+last),2)
        s=[step("last",last,"1","a+(c-1)b"),step("sum",total,"1","c(a+last)/2")]
        ok=total==sum(a+i*b for i in range(c)) and last-a==(c-1)*b
    elif family=="sets":
        p,q=a+c,b+c
        fr=f"Deux ensembles finis ont {p} et {q} éléments, dont {c} communs. Donne la taille de leur union et celle de leur différence symétrique."
        en=f"Two finite sets have {p} and {q} elements, including {c} shared. Give union and symmetric difference sizes."
        u=p+q-c;d=u-c
        s=[step("union",u,"1","p+q-c"),step("symmetric_difference",d,"1","union-c")]
        A=set(range(p));B=set(range(a,a+q))
        ok=u==len(A|B) and d==len(A^B)
    elif family=="boolean_constraints":
        fr=f"Parmi {a+b} variables booléennes indépendantes, {a} sont imposées vraies. Donne le nombre de variables libres et le nombre d'affectations compatibles."
        en=f"Of {a+b} independent Boolean variables, {a} must be true. Give the number of free variables and satisfying assignments."
        free=b;n=2**free
        s=[step("free",free,"1","total-fixed"),step("assignments",n,"1","2^free")]
        ok=n*2**a==2**(a+b) and free+a==a+b
    elif family=="motion":
        fr=f"Un mobile a une vitesse initiale {a} m/s, une accélération constante {b} m/s² pendant {c} s. Calcule sa vitesse finale et son déplacement."
        en=f"An object has initial velocity {a} m/s and constant acceleration {b} m/s² for {c} s. Find final velocity and displacement."
        v=a+b*c;d=F((a+v)*c,2)
        s=[step("velocity",v,"m/s","v0+at"),step("displacement",d,"m","(v0+v)t/2")]
        ok=v-a==b*c and d==a*c+F(b*c*c,2)
    elif family=="work_energy":
        fr=f"Une masse {a} kg passe de {b} m/s à {b+c} m/s en mécanique classique. Calcule les énergies cinétiques initiale et finale, puis leur variation."
        en=f"In classical mechanics, a {a} kg mass changes speed from {b} m/s to {b+c} m/s. Find initial and final kinetic energies, then their change."
        e1=F(a*b*b,2);e2=F(a*(b+c)**2,2);de=e2-e1
        s=[step("initial",e1,"J","mv1^2/2"),step("final",e2,"J","mv2^2/2"),step("change",de,"J","final-initial")]
        ok=2*de==a*c*(2*b+c) and 2*e1==a*b*b and e2==e1+de
    elif family=="solution_mix":
        fr=f"On mélange {a} L à {b} mol/L et {c} L d'eau pure. Supposer les volumes additifs et aucune perte. Calcule les moles, le volume final et la concentration."
        en=f"Mix {a} L at {b} mol/L with {c} L pure water. Assume additive volumes and no loss. Find moles, final volume and concentration."
        n=a*b;v=a+c;con=F(n,v)
        s=[step("moles",n,"mol","C1*V1"),step("volume",v,"L","V1+Vwater"),step("concentration",con,"mol/L","n/V")]
        ok=con*v==a*b and v-a==c
    elif family=="solute_mass":
        fr=f"Une solution de {a} L contient un soluté à {b} mol/L, de masse molaire {c} g/mol. Calcule la quantité de matière et la masse du soluté."
        en=f"A {a} L solution has solute concentration {b} mol/L and molar mass {c} g/mol. Find amount and solute mass."
        n=a*b;m=n*c
        s=[step("amount",n,"mol","CV"),step("mass",m,"g","nM")]
        ok=F(m,c*a)==b and n*c==m
    elif family=="loop_count":
        fr=f"Un algorithme exécute {a} itérations externes. À chacune, il exécute {b} itérations internes de {c} opérations élémentaires. Donne le nombre d'itérations internes cumulées puis d'opérations."
        en=f"An algorithm runs {a} outer iterations, each with {b} inner iterations of {c} primitive operations. Give total inner iterations and operations."
        n=a*b;ops=n*c
        s=[step("iterations",n,"1","a*b"),step("operations",ops,"1","iterations*c")]
        ok=ops==sum(c for _ in range(a) for _ in range(b)) and n==sum(b for _ in range(a))
    elif family=="buffer":
        fr=f"Un tableau contient {a} lignes de {b} éléments de {c} octets. Sans surcoût, calcule les octets par ligne et les octets totaux."
        en=f"An array has {a} rows of {b} elements of {c} bytes. With no overhead, find bytes per row and total bytes."
        row=b*c;total=a*row
        s=[step("row_bytes",row,"byte","columns*element_bytes"),step("total_bytes",total,"byte","rows*row_bytes")]
        ok=total==sum(row for _ in range(a)) and total//c==a*b
    elif family=="series":
        fr=f"Deux résistances idéales de {a} et {b} ohms en série sont traversées par {c} A. Donne résistance totale, tension totale et puissance totale."
        en=f"Two ideal series resistors of {a} and {b} ohms carry {c} A. Find total resistance, voltage and power."
        r=a+b;u=r*c;p=u*c
        s=[step("resistance",r,"ohm","R1+R2"),step("voltage",u,"V","RI"),step("power",p,"W","UI")]
        ok=u==a*c+b*c and p==a*c*c+b*c*c and r-a==b
    elif family=="parallel":
        fr=f"Deux résistances idéales de {a} et {b} ohms sont en parallèle sous {c} V. Donne les deux courants et le courant total."
        en=f"Two ideal parallel resistors of {a} and {b} ohms have {c} V across them. Find both branch currents and total current."
        i1=F(c,a);i2=F(c,b);total=i1+i2
        s=[step("current1",i1,"A","U/R1"),step("current2",i2,"A","U/R2"),step("total_current",total,"A","I1+I2")]
        ok=total*a*b==c*(a+b) and i1*a==i2*b==c
    elif family=="mechanical_work":
        fr=f"Une force constante {a} N agit dans le sens d'un déplacement {b} m pendant {c} s. Calcule le travail et la puissance moyenne."
        en=f"A constant {a} N force acts along a {b} m displacement over {c} s. Find work and average power."
        w=a*b;p=F(w,c)
        s=[step("work",w,"J","F*d"),step("power",p,"W","W/t")]
        ok=p*c==a*b and F(w,a)==b
    elif family=="pressure":
        fr=f"Une charge uniforme de {a} N est répartie sur {b} surfaces de {c} m² chacune. Donne l'aire totale et la pression moyenne."
        en=f"A uniform {a} N load is distributed across {b} surfaces of {c} m² each. Find total area and mean pressure."
        area=b*c;p=F(a,area)
        s=[step("area",area,"m^2","count*area_per_surface"),step("pressure",p,"Pa","force/area")]
        ok=p*b*c==a and area//b==c
    elif family=="measurements":
        fr=f"Trois mesures valent {a}, {a+b} et {a+b+c} cm. Donne la moyenne et l'étendue."
        en=f"Three measurements are {a}, {a+b} and {a+b+c} cm. Find mean and range."
        values=[a,a+b,a+b+c];mean=F(sum(values),3);spread=max(values)-min(values)
        s=[step("mean",mean,"cm","sum/3"),step("range",spread,"cm","max-min")]
        ok=sum(v-mean for v in values)==0 and spread==b+c
    elif family=="weighted_mean":
        fr=f"Un groupe de {a} mesures a une moyenne {b} cm et un second groupe de {c} mesures a une moyenne {b+2} cm. Donne l'effectif total et la moyenne globale."
        en=f"A group of {a} measurements has mean {b} cm and a second group of {c} measurements has mean {b+2} cm. Find total count and overall mean."
        n=a+c;mean=F(a*b+c*(b+2),n)
        s=[step("count",n,"1","n1+n2"),step("mean",mean,"cm","(n1*m1+n2*m2)/n")]
        ok=(mean-b)*n==2*c and b<mean<b+2
    else:
        raise ValueError("Unknown family")
    if not ok:
        raise RuntimeError("Invariant check failed")
    return fr if lang=="fr" else en,s

FAMILIES={
    "math":("linear_system","sequence"),"logic":("sets","boolean_constraints"),
    "physics":("motion","work_energy"),"chemistry":("solution_mix","solute_mass"),
    "computing":("loop_count","buffer"),"electricity":("series","parallel"),
    "engineering":("mechanical_work","pressure"),"experiment":("measurements","weighted_mean")
}

def generate():
    rng=random.Random(SEED)
    result={}
    seen=set()
    for split,n,lo,hi in (("train",48,2,20),("validation",12,21,30),("transfer",12,31,40)):
        rows=[]
        for domain,families in FAMILIES.items():
            family=families[split=="transfer"]
            for lang in ("fr","en"):
                count=0
                for _ in range(10000):
                    if count==n:
                        break
                    a,b,c=(rng.randint(lo,hi) for _ in range(3))
                    q,s=task(family,a,b,c,lang)
                    if q in seen:
                        continue
                    seen.add(q)
                    row={"split":split,"domain":domain,"family":family,"language":lang,"difficulty":"multi_step_transfer" if split=="transfer" else "multi_step",
                         "question":q,"steps":s,"origin":"original_synthetic_template","independent_semantic_review":False}
                    row["id"]=digest(row)
                    rows.append(row);count+=1
                if count!=n:
                    raise RuntimeError("Sampling exhausted")
        result[split]=rows
    return result

def validate(splits):
    if splits!=generate():
        raise ValueError("Noncanonical corpus")
    counts={k:len(v) for k,v in splits.items()}
    if counts!={"train":768,"validation":192,"transfer":192}:
        raise ValueError("Invalid counts")
    ids=[r["id"] for rows in splits.values() for r in rows]
    if len(ids)!=len(set(ids)):
        raise ValueError("Duplicate task ID")
    return {"version":VERSION,"seed":SEED,"counts":counts,"corpus_sha256":digest(splits),
            "domains":{k:dict(Counter(r["domain"] for r in v)) for k,v in splits.items()},
            "training_performed":False,"independent_semantic_review":False}

def grade(split,outputs):
    if split not in ("validation","transfer"):
        raise ValueError("Evaluation split required")
    rows=generate()[split]
    if not isinstance(outputs,list) or len(outputs)!=len(rows):
        raise ValueError("Complete output set required")
    found={}
    for r in outputs:
        if not isinstance(r,dict) or set(r)!={"id","steps"} or not isinstance(r["id"],str) or r["id"] in found or not isinstance(r["steps"],list) or len(r["steps"])>3:
            raise ValueError("Invalid output")
        found[r["id"]]=r["steps"]
    if set(found)!={r["id"] for r in rows}:
        raise ValueError("Unexpected task IDs")
    report={}
    for r in rows:
        expected=r["steps"];actual=found[r["id"]]
        correct=0
        # Explicitly require ordered step keys, values and exact unit strings.
        for i,e in enumerate(expected):
            if i>=len(actual):break
            a=actual[i]
            if not isinstance(a,dict) or not {"key","answer","unit"}<=set(a) or not set(a)<={"key","answer","unit","formula"} or not all(isinstance(v,str) and len(v)<=200 for v in a.values()):
                continue
            try:
                correct+=int(a["key"]==e["key"] and a["unit"]==e["unit"] and rational(a["answer"])==rational(e["answer"]))
            except ValueError:
                pass
        stats=report.setdefault(r["domain"],{"tasks":0,"all_steps_correct":0,"steps":0,"correct_steps":0})
        stats["tasks"]+=1;stats["steps"]+=len(expected);stats["correct_steps"]+=correct
        stats["all_steps_correct"]+=int(correct==len(expected)==len(actual))
    return {"split":split,"domains":report,"total_tasks":len(rows),"all_steps_correct":sum(x["all_steps_correct"] for x in report.values()),
            "outputs_sha256":digest(outputs),"reasoning_semantics_verified":False,"independent_execution_verified":False}

def export(destination):
    destination=Path(destination)
    if destination.exists():
        raise FileExistsError(destination)
    destination.parent.mkdir(parents=True,exist_ok=True)
    splits=generate();manifest=validate(splits);hashes={}
    with tempfile.TemporaryDirectory(dir=destination.parent,prefix=".advanced-") as temp:
        stage=Path(temp)/"dataset";stage.mkdir()
        def write(name,rows):
            raw="".join(canonical(r)+"\n" for r in rows).encode()
            (stage/name).write_bytes(raw);hashes[name]=hashlib.sha256(raw).hexdigest()
        for name,rows in splits.items():
            prompts=[{k:r[k] for k in ("id","domain","language","question","difficulty")}|
                     {"required_steps":[{"key":s["key"],"unit":s["unit"]} for s in r["steps"]]} for r in rows]
            if name=="train":
                write("train.jsonl",[p|{"completion":canonical({"steps":r["steps"]})} for p,r in zip(prompts,rows)])
            else:
                write(name+".jsonl",prompts)
                write(name+"_keys.jsonl",[{"id":r["id"],"steps":r["steps"]} for r in rows])
        manifest["files_sha256"]=hashes
        (stage/"manifest.json").write_text(json.dumps(manifest,indent=2,ensure_ascii=False),encoding="utf-8")
        stage.rename(destination)
    return manifest

def main():
    p=argparse.ArgumentParser(description=__doc__)
    sub=p.add_subparsers(dest="action",required=True)
    sub.add_parser("export").add_argument("destination",type=Path)
    g=sub.add_parser("grade");g.add_argument("split",choices=("validation","transfer"));g.add_argument("outputs",type=Path)
    a=p.parse_args()
    if a.action=="export":
        result=export(a.destination)
    else:
        with a.outputs.open("rb") as f:
            raw=f.read(2*1024*1024+1)
        if len(raw)>2*1024*1024:p.error("Output exceeds limit")
        result=grade(a.split,json.loads(raw))
    print(json.dumps(result,ensure_ascii=False,indent=2))

if __name__=="__main__":
    main()
