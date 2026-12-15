"""Versioned bilingual scientific curriculum with exact, explicit intermediate steps.
Separate from the frozen 6384-example baseline. Synthetic, not externally reviewed."""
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
from .sapiens_unified import normalized
from .sapiens_supremacy import combined

VERSION="absolute-methods-v1"
FAMILIES={
 "mechanics":("braking","acceleration_distance"),
 "electricity":("parallel_power","series_drop"),
 "chemistry":("dilution","solution_mass"),
 "statistics":("combined_mean","missing_observation"),
 "computing":("storage_budget","pipeline_rate"),
 "geometry":("hollow_box","scaled_area"),
 "thermal":("mix_temperature","heating_time"),
 "economics":("discount_tax","unit_margin"),
}
SPLITS=(("train",256,2,40),("validation",32,41,60),("transfer",32,61,80))
def task(f,a,b,c,lang):
    if lang not in ("fr","en") or any(type(x) is not int or not 2<=x<=80 for x in (a,b,c)):raise ValueError("Invalid task parameters")
    # Each example includes two named quantities, with an independent algebraic check.
    if f=="braking":
        fr=f"Un mobile avance à {a*b} m/s et freine uniformément avec une décélération de {a} m/s². Le freinage commence à t=0. Calcule la durée puis la distance avant l'arrêt."
        en=f"A body moves at {a*b} m/s and brakes uniformly at {a} m/s². Braking starts at t=0. Find stopping time and stopping distance."
        x=F(a*b,a);y=F(a*b)*x-F(a)*x*x/2;keys=("time","distance");units=("s","m");ok=a*x==a*b and 2*a*y==(a*b)**2
    elif f=="acceleration_distance":
        fr=f"Un mobile a une vitesse initiale de {a} m/s et une accélération constante de {b} m/s² pendant {c} s, dans le même sens. Calcule la vitesse finale puis la distance parcourue."
        en=f"A body starts at {a} m/s and accelerates at {b} m/s² in the same direction for {c} s. Find final velocity then distance travelled."
        x=F(a+b*c);y=F(a*c)+F(b*c*c,2);keys=("velocity","distance");units=("m/s","m");ok=x-a==b*c and 2*y==(a+x)*c
    elif f=="parallel_power":
        fr=f"Deux résistances idéales de {a} et {b} ohms sont branchées en parallèle sur une source idéale de {c} V. Calcule le courant total puis la puissance totale."
        en=f"Two ideal resistors of {a} and {b} ohms are in parallel across an ideal {c} V source. Find total current then total power."
        x=F(c,a)+F(c,b);y=c*x;keys=("current","power");units=("A","W");ok=x*a*b==c*(a+b) and y==F(c*c,a)+F(c*c,b)
    elif f=="series_drop":
        fr=f"Deux résistances idéales de {a} et {b} ohms sont en série sous {c} V. Calcule le courant puis la tension aux bornes de la seconde."
        en=f"Two ideal resistors of {a} and {b} ohms are in series across {c} V. Find the current then voltage across the second resistor."
        x=F(c,a+b);y=b*x;keys=("current","voltage");units=("A","V");ok=a*x+y==c and y*(a+b)==b*c
    elif f=="dilution":
        fr=f"Une solution de {a} L contient {b} g/L de soluté. On ajoute de l'eau jusqu'à un volume final de {a+c} L, sans perte de soluté. Calcule la masse de soluté puis la concentration finale."
        en=f"A {a} L solution contains {b} g/L of solute. Water is added to a final volume of {a+c} L, without losing solute. Find solute mass then final concentration."
        x=F(a*b);y=x/(a+c);keys=("mass","concentration");units=("g","g/L");ok=x/a==b and y*(a+c)==x and y<b
    elif f=="solution_mass":
        fr=f"Une solution de {a*b} g a une fraction massique de soluté égale à 1/{b}. On ajoute {c} g de soluté pur, entièrement dissous. Calcule la nouvelle masse de soluté puis sa fraction massique."
        en=f"A {a*b} g solution has solute mass fraction 1/{b}. Add {c} g of pure solute, fully dissolved. Find new solute mass then mass fraction."
        x=F(a+c);y=x/(a*b+c);keys=("mass","fraction");units=("g","1");ok=(x-c)*b==a*b and y*(a*b+c)==x and 0<y<1
    elif f=="combined_mean":
        fr=f"Un groupe de {a} mesures a une moyenne de {b}. Un second groupe de {c} mesures a une moyenne de {a+b}. Calcule la somme de toutes les mesures puis la moyenne globale."
        en=f"A group of {a} measurements has mean {b}. A second group of {c} measurements has mean {a+b}. Find the sum of all measurements then the combined mean."
        x=F(a*b+c*(a+b));y=x/(a+c);keys=("sum","mean");units=("1","1");ok=x==b*(a+c)+a*c and y*(a+c)==x and b<y<a+b
    elif f=="missing_observation":
        fr=f"Une série de {a+1} valeurs a une moyenne de {b+c}. La somme des {a} premières valeurs vaut {a*b}. Calcule la somme totale puis la dernière valeur."
        en=f"A series of {a+1} values has mean {b+c}. The sum of the first {a} values is {a*b}. Find the total sum then the final value."
        x=F((a+1)*(b+c));y=x-a*b;keys=("sum","last");units=("1","1");ok=x/(a+1)==b+c and y==b+(a+1)*c
    elif f=="storage_budget":
        fr=f"Un système contient {a} fichiers de {b} Mio chacun. Il réserve en plus {c} Mio de métadonnées. Calcule la taille des fichiers puis l'espace total utilisé."
        en=f"A system holds {a} files of {b} MiB each and reserves another {c} MiB for metadata. Find total file size then total space used."
        x=F(a*b);y=x+c;keys=("files","total");units=("MiB","MiB");ok=x/a==b and y-x==c
    elif f=="pipeline_rate":
        fr=f"Un traitement séquentiel de {a} lots dure {b} s par lot et comporte une préparation unique de {c} s. Calcule la durée totale puis le débit moyen en lots/s."
        en=f"A sequential process runs {a} batches at {b} s per batch, with one setup lasting {c} s. Find total time then average throughput in batches/s."
        x=F(a*b+c);y=F(a)/x;keys=("time","rate");units=("s","batches/s");ok=(x-c)/a==b and y*x==a
    elif f=="hollow_box":
        fr=f"Un bloc de dimensions {a+c}, {b+c}, {c+1} cm contient une cavité de dimensions {a}, {b}, {c} cm. Calcule le volume extérieur puis le volume de matière, en supposant la cavité entièrement intérieure."
        en=f"A block measuring {a+c}, {b+c}, {c+1} cm contains a cavity measuring {a}, {b}, {c} cm. Find outer volume then material volume, assuming the cavity is fully inside."
        x=F((a+c)*(b+c)*(c+1));y=x-a*b*c;keys=("outer","material");units=("cm3","cm3");ok=x/(c+1)==(a+c)*(b+c) and y+a*b*c==x and y>0
    elif f=="scaled_area":
        fr=f"Un rectangle de côtés {a} et {b} cm est agrandi avec un facteur linéaire {c}. Calcule son aire initiale puis son aire après agrandissement."
        en=f"A rectangle with sides {a} and {b} cm is enlarged by linear scale factor {c}. Find its original area then enlarged area."
        x=F(a*b);y=x*c*c;keys=("original","scaled");units=("cm2","cm2");ok=x/a==b and y==(a*c)*(b*c)
    elif f=="mix_temperature":
        fr=f"On mélange {a} kg d'eau à {b} °C et {c} kg d'eau à {b+10} °C. Pas de pertes, pas de changement de phase, même capacité thermique massique constante. Calcule la masse totale puis la température d'équilibre."
        en=f"Mix {a} kg of water at {b} °C and {c} kg at {b+10} °C. No losses, no phase change, same constant specific heat. Find total mass then equilibrium temperature."
        x=F(a+c);y=F(a*b+c*(b+10))/x;keys=("mass","temperature");units=("kg","degC");ok=x-a==c and a*(y-b)==c*(b+10-y) and b<y<b+10
    elif f=="heating_time":
        fr=f"Un corps de capacité thermique totale {a*b} J/K doit être chauffé de {c} K. Un chauffage idéal fournit une puissance constante de {b} W, sans pertes. Calcule l'énergie puis la durée."
        en=f"A body with total heat capacity {a*b} J/K must be heated by {c} K. An ideal heater delivers constant power {b} W, without losses. Find energy then time."
        x=F(a*b*c);y=x/b;keys=("energy","time");units=("J","s");ok=x/c==a*b and y==a*c
    elif f=="discount_tax":
        fr=f"Un prix hors taxe de {a*b} unités monétaires reçoit une remise de {b} %, puis une taxe de {c} % sur le prix remisé. Sans arrondi intermédiaire, calcule le prix remisé puis le prix final."
        en=f"A pre-tax price of {a*b} currency units receives a {b}% discount, then a {c}% tax on the discounted price. Without intermediate rounding, find discounted price then final price."
        x=F(a*b*(100-b),100);y=x*F(100+c,100);keys=("discounted","final");units=("currency","currency");ok=100*x==a*b*(100-b) and y-x==x*c/100
    elif f=="unit_margin":
        fr=f"Une entreprise vend {a} objets à {b+c} unités monétaires chacun. Le coût variable est de {b} par objet, sans autre coût. Calcule la recette puis la marge totale."
        en=f"A business sells {a} items at {b+c} currency units each. Variable cost is {b} per item, with no other costs. Find revenue then total margin."
        x=F(a*(b+c));y=x-a*b;keys=("revenue","margin");units=("currency","currency");ok=x/a==b+c and y==a*c
    else:raise ValueError("Unknown family")
    if not ok:raise RuntimeError("Independent algebraic invariant failed")
    instruction=(" Réponds uniquement en JSON avec steps, deux objets dans cet ordre, chacun avec key, answer (chaîne rationnelle exacte) et unit : " if lang=="fr" else " Return only JSON with steps, two objects in this order, each with key, answer (exact rational string) and unit: ")
    return (fr if lang=="fr" else en)+instruction+canonical([{"key":k,"unit":u} for k,u in zip(keys,units)]),canonical({"steps":[{"key":k,"answer":str(v),"unit":u} for k,u,v in zip(keys,units,(x,y))]})

def grade(row,output):
    if not isinstance(output,str) or len(output)>8192:return False
    def unique(pairs):
        obj={}
        for k,v in pairs:
            if k in obj:raise ValueError("Duplicate key")
            obj[k]=v
        return obj
    try:
        a=json.loads(output,object_pairs_hook=unique);b=json.loads(row["completion"])
        if not isinstance(a,dict) or set(a)!={"steps"} or not isinstance(a["steps"],list) or len(a["steps"])!=2:return False
        return all(isinstance(x,dict) and set(x)=={"key","answer","unit"} and x["key"]==y["key"] and x["unit"]==y["unit"] and rational(x["answer"])==rational(y["answer"]) for x,y in zip(a["steps"],b["steps"]))
    except (ValueError,TypeError,KeyError,RecursionError):return False

def generate():
    rng=random.Random(2026121502);rows={};seen=set()
    for split,n,lo,hi in SPLITS:
        rows[split]=[]
        for domain,families in FAMILIES.items():
            family=families[split=="transfer"];count=0
            for _ in range(40000):
                if count==n:break
                vals=[rng.randint(lo,hi) for _ in range(3)]
                examples=[task(family,*vals,lang) for lang in ("fr","en")]
                prompts=[normalized(p) for p,_ in examples]
                if len(set(prompts))!=2 or any(p in seen for p in prompts):continue
                group=digest({"family":family,"prompts":prompts})
                for lang,(prompt,completion) in zip(("fr","en"),examples):
                    row={"source":"absolute_methods","domain":domain,"family":family,"language":lang,"split":split,"prompt":prompt,"completion":completion,"values":vals[:],"translation_group":group,"origin":"project_generated_synthetic","rights_reviewed":False}
                    row["id"]="absolute:"+digest(row)
                    rows[split].append(row)
                seen.update(prompts);count+=1
            if count!=n:raise RuntimeError("Sampling exhausted")
    return rows

def validate(rows):
    if rows!=generate():raise ValueError("Noncanonical corpus")
    counts={s:len(v) for s,v in rows.items()}
    if counts!={"train":4096,"validation":512,"transfer":512}:raise RuntimeError("Unexpected corpus counts")
    groups={};ids=set();prompts=set();families={s:set() for s in rows};stats=Counter()
    for split,items in rows.items():
        for r in items:
            p=normalized(r["prompt"])
            if r["id"] in ids or p in prompts or not grade(r,r["completion"]):raise ValueError("Invalid/duplicate canonical example")
            ids.add(r["id"]);prompts.add(p);families[split].add(r["family"])
            g=groups.setdefault(r["translation_group"],{"split":split,"languages":set(),"completion":r["completion"]})
            if g["split"]!=split or r["language"] in g["languages"] or g["completion"]!=r["completion"]:raise ValueError("Translation group leak")
            g["languages"].add(r["language"]);stats[(split,r["domain"],r["language"])]+=1
    if any(g["languages"]!={"fr","en"} for g in groups.values()) or families["transfer"]&(families["train"]|families["validation"]):raise ValueError("Invalid split isolation")
    return {"version":VERSION,"counts":counts,"translation_groups":len(groups),"domains":sorted(FAMILIES),"families":{s:sorted(v) for s,v in families.items()},"groups":[{"split":s,"domain":d,"language":l,"examples":n} for (s,d,l),n in sorted(stats.items())],"corpus_sha256":digest(rows),"canonical_targets_checked":len(ids),"independent_review":False,"semantic_contamination_excluded":False,"rights_reviewed":False,"training_performed":False}

def inventory():
    old,om=combined();new=generate();nm=validate(new)
    old_prompts={normalized(r["prompt"]) for items in old.values() for r in items}
    if any(normalized(r["prompt"]) in old_prompts for items in new.values() for r in items):raise ValueError("Exact overlap with frozen corpus")
    counts={s:om["counts"][s]+nm["counts"][s] for s in old}
    return {"baseline":om["counts"],"baseline_sha256":om["corpus_sha256"],"new_corpus":nm,"total_counts":counts,"total_examples":sum(counts.values()),"integrated_into_training_runner":False,"automatic_promotion":False}

def export(destination):
    dest=Path(destination)
    if dest.exists():raise FileExistsError(dest)
    rows=generate();manifest=validate(rows);hashes={}
    with tempfile.TemporaryDirectory(dir=dest.parent,prefix=".absolute-") as tmp:
        stage=Path(tmp)/"data";stage.mkdir()
        def write(name,items):
            raw="".join(canonical(r)+"\n" for r in items).encode("utf-8")
            (stage/name).write_bytes(raw);hashes[name]=hashlib.sha256(raw).hexdigest()
        for split,items in rows.items():
            public=[{k:r[k] for k in ("id","source","domain","family","language","prompt","translation_group")} for r in items]
            if split=="train":write("train.jsonl",[p|{"completion":r["completion"]} for p,r in zip(public,items)])
            else:
                write(split+".jsonl",public)
                write(split+"_keys.jsonl",[{"id":r["id"],"completion":r["completion"]} for r in items])
        manifest["files_sha256"]=hashes
        (stage/"manifest.json").write_text(canonical(manifest),encoding="utf-8")
        stage.rename(dest)
    return manifest

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--export",type=Path)
    a=p.parse_args()
    print(json.dumps(export(a.export) if a.export else inventory(),indent=2,ensure_ascii=False))
if __name__=="__main__":main()
