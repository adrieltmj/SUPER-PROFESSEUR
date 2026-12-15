"""Additional bilingual scientific exercises; separate from the pinned pilot."""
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

VERSION="expanded-stem-v1"
FAMILIES={"geometry":("trapezoid","annulus_factor"),"mechanics":("momentum","recoil"),
          "chemistry":("mass_fraction","mix_fraction"),"electricity":("charge","charge_segments"),
          "statistics":("frequency","combined_frequency"),"computing":("throughput","serial_throughput")}

def task(f,a,b,c,lang):
    if f=="trapezoid":
        fr=f"Un trapèze a pour bases {a} et {b} cm et hauteur {c} cm. Calcule son aire."
        en=f"A trapezoid has bases {a} and {b} cm and height {c} cm. Find its area."
        x=F((a+b)*c,2);unit="cm2";ok=2*x==(a+b)*c
    elif f=="annulus_factor":
        fr=f"Un anneau a un rayon extérieur {a+b} cm et intérieur {a} cm. Calcule son aire divisée par pi."
        en=f"A ring has outer radius {a+b} cm and inner radius {a} cm. Find its area divided by pi."
        x=F((a+b)**2-a*a);unit="cm2";ok=x==b*(2*a+b)
    elif f=="momentum":
        fr=f"Un objet de {a} kg avance à {b} m/s avec un second objet de {c} kg à la même vitesse. Calcule la quantité de mouvement totale."
        en=f"A {a} kg object and a {c} kg object both move at {b} m/s in the same direction. Find total momentum."
        x=F((a+c)*b);unit="kg*m/s";ok=x==a*b+c*b
    elif f=="recoil":
        fr=f"Deux masses initialement au repos de {a} et {b} kg se séparent sans force extérieure. La première atteint {c} m/s. Donne la vitesse signée de la seconde."
        en=f"Two initially stationary masses of {a} and {b} kg separate without external force. The first reaches {c} m/s. Give the signed velocity of the second."
        x=F(-a*c,b);unit="m/s";ok=a*c+b*x==0
    elif f=="mass_fraction":
        fr=f"Un mélange contient {a} g de soluté et {b+c} g de solvant. Calcule la fraction massique du soluté, sans pourcentage."
        en=f"A mixture has {a} g solute and {b+c} g solvent. Find its solute mass fraction, not percent."
        x=F(a,a+b+c);unit="1";ok=0<x<1 and x*(a+b+c)==a
    elif f=="mix_fraction":
        fr=f"On mélange {a} g de solution de fraction massique 1/{b} avec {c} g de solvant pur. Calcule la nouvelle fraction massique."
        en=f"Mix {a} g solution of mass fraction 1/{b} with {c} g pure solvent. Find the new mass fraction."
        x=F(a,b*(a+c));unit="1";ok=x*(a+c)==F(a,b) and x<F(1,b)
    elif f=="charge":
        fr=f"Un courant constant de {a} A traverse un circuit pendant {b+c} s. Calcule la charge transférée."
        en=f"A constant current of {a} A flows for {b+c} s. Find transferred charge."
        x=F(a*(b+c));unit="C";ok=x==a*b+a*c
    elif f=="charge_segments":
        fr=f"Un courant de {a} A circule pendant {b} s, puis de {c} A pendant {b} s. Calcule la charge totale."
        en=f"Current is {a} A for {b} s, then {c} A for {b} s. Find total charge."
        x=F((a+c)*b);unit="C";ok=x==a*b+c*b
    elif f=="frequency":
        fr=f"Une expérience donne {a} succès et {b+c} échecs. Calcule la fréquence relative des succès."
        en=f"An experiment yields {a} successes and {b+c} failures. Find relative success frequency."
        x=F(a,a+b+c);unit="1";ok=0<x<1 and x*(a+b+c)==a
    elif f=="combined_frequency":
        fr=f"Un groupe de {a+b} essais compte {a} succès. Un second groupe de {c+b} essais compte {c} succès. Calcule la fréquence globale des succès."
        en=f"A group of {a+b} trials has {a} successes. A second group of {c+b} trials has {c} successes. Find overall success frequency."
        x=F(a+c,a+c+2*b);unit="1";ok=x*(a+c+2*b)==a+c
    elif f=="throughput":
        fr=f"Un système traite {a*b} fichiers en {b+c} s. Calcule son débit moyen en fichiers/s."
        en=f"A system processes {a*b} files in {b+c} s. Find its mean throughput in files/s."
        x=F(a*b,b+c);unit="files/s";ok=x*(b+c)==a*b
    elif f=="serial_throughput":
        fr=f"Un système traite {a} fichiers en {b} s puis {a} autres en {c} s. Calcule son débit global en fichiers/s."
        en=f"A system processes {a} files in {b} s then another {a} in {c} s. Find overall throughput in files/s."
        x=F(2*a,b+c);unit="files/s";ok=x*(b+c)==2*a
    else:raise ValueError("Unknown family")
    if not ok:raise RuntimeError("Target invariant failed")
    instruction=" Réponds en JSON avec answer (chaîne rationnelle) et unit." if lang=="fr" else " Return JSON with answer (rational string) and unit."
    return (fr if lang=="fr" else en)+instruction+" unit: "+unit,canonical({"answer":str(x),"unit":unit})

def generate():
    rng=random.Random(20261231);seen=set();result={}
    for split,n,lo,hi in (("train",200,2,50),("validation",40,51,70),("transfer",40,71,90)):
        rows=[]
        for domain,families in FAMILIES.items():
            family=families[split=="transfer"]
            for lang in ("fr","en"):
                count=0
                for _ in range(20000):
                    if count==n:break
                    values=[rng.randint(lo,hi) for _ in range(3)]
                    prompt,completion=task(family,*values,lang)
                    if prompt in seen:continue
                    seen.add(prompt)
                    row={"source":"expanded","domain":domain,"family":family,"language":lang,"split":split,
                         "prompt":prompt,"completion":completion,"values":values,"origin":"synthetic_template"}
                    row["id"]="expanded:"+digest(row)
                    rows.append(row);count+=1
                if count!=n:raise RuntimeError("Sampling exhausted")
        result[split]=rows
    return result

def validate(rows):
    if rows!=generate():raise ValueError("Noncanonical expanded corpus")
    counts={k:len(v) for k,v in rows.items()}
    if counts!={"train":2400,"validation":480,"transfer":480}:raise ValueError("Unexpected counts")
    return {"version":VERSION,"counts":counts,"corpus_sha256":digest(rows),"independent_semantic_review":False,
            "training_performed":False}

def grade(row,output):
    try:
        a=json.loads(output);b=json.loads(row["completion"])
        return isinstance(a,dict) and set(a)=={"answer","unit"} and a["unit"]==b["unit"] and rational(a["answer"])==rational(b["answer"])
    except (ValueError,TypeError,KeyError,RecursionError):return False

def export(destination):
    dest=Path(destination)
    if dest.exists():raise FileExistsError(dest)
    dest.parent.mkdir(parents=True,exist_ok=True)
    rows=generate();manifest=validate(rows);hashes={}
    with tempfile.TemporaryDirectory(dir=dest.parent) as tmp:
        stage=Path(tmp)/"data";stage.mkdir()
        def write(name,items):
            raw="".join(canonical(r)+"\n" for r in items).encode()
            (stage/name).write_bytes(raw);hashes[name]=hashlib.sha256(raw).hexdigest()
        for split,items in rows.items():
            public=[{k:r[k] for k in ("id","source","domain","family","language","prompt")} for r in items]
            if split=="train":write("train.jsonl",[p|{"completion":r["completion"]} for p,r in zip(public,items)])
            else:
                write(split+".jsonl",public)
                write(split+"_keys.jsonl",[{"id":r["id"],"completion":r["completion"]} for r in items])
        manifest["files_sha256"]=hashes
        (stage/"manifest.json").write_text(canonical(manifest),encoding="utf-8")
        stage.rename(dest)
    return manifest

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("destination",type=Path)
    print(json.dumps(export(p.parse_args().destination),indent=2))
