"""Original bilingual quantitative STEM curriculum; no external or private data."""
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

VERSION="universal-stem-v1"
SEED=20261215
# domain, family, split role, FR question/method, EN question/method, unit,
# exact target and a separate invariant checker. a,b are positive integers.
SPECS=(
("math","linear","base","Résous {a}x + {b} = {c}. Donne x.","Isoler x : soustraire le terme constant puis diviser par le coefficient.","Solve {a}x + {b} = {c}. Give x.","Isolate x by subtracting the constant then dividing by the coefficient.","1",lambda a,b:F(a*b+b-b,a),lambda a,b,x:a*x+b==a*b+b),
("math","quadratic_positive","transfer","Trouve la racine positive de x² = {c}.","Prendre la racine carrée positive.","Find the positive root of x² = {c}.","Take the positive square root.","1",lambda a,b:F(a),lambda a,b,x:x>0 and x*x==a*a),
("logic","truth_rows","base","Une table de vérité contient {a} variables booléennes indépendantes. Combien de lignes ?","Chaque variable a deux états : multiplier par deux pour chaque variable.","A truth table has {a} independent Boolean variables. How many rows?","Each variable has two states: multiply by two for each variable.","1",lambda a,b:F(2**a),lambda a,b,x:x==1<<a),
("logic","false_implication_rows","transfer","Sur {a} variables booléennes indépendantes, dont P et Q distinctes, combien d'affectations rendent P implique Q faux ?","Fixer P vrai et Q faux ; les autres variables sont libres.","Among {a} independent Boolean variables including distinct P and Q, how many assignments make P implies Q false?","Fix P true and Q false; the other variables are free.","1",lambda a,b:F(2**(a-2)),lambda a,b,x:4*x==2**a),
("physics","kinetic","base","Une masse de {a} kg se déplace à {b} m/s en mécanique classique. Calcule son énergie cinétique en J.","Appliquer E = mv²/2.","A {a} kg mass moves at {b} m/s in classical mechanics. Find its kinetic energy in J.","Apply E = mv²/2.","J",lambda a,b:F(a*b*b,2),lambda a,b,x:2*x==a*b*b),
("physics","acceleration","transfer","Un mobile part du repos et accélère constamment à {a} m/s² durant {b} s. Calcule la distance en m.","Appliquer d = at²/2 pour un départ au repos.","An object starts at rest with constant acceleration {a} m/s² for {b} s. Find distance in m.","Apply d = at²/2 for zero initial velocity.","m",lambda a,b:F(a*b*b,2),lambda a,b,x:2*x==a*b*b),
("chemistry","concentration","base","Une solution contient {a} mol de soluté dans un volume total de {b} L. Calcule la concentration en mol/L.","Diviser la quantité de matière par le volume de solution.","A solution contains {a} mol of solute in a total volume of {b} L. Find concentration in mol/L.","Divide amount of substance by solution volume.","mol/L",lambda a,b:F(a,b),lambda a,b,x:x*b==a),
("chemistry","dilution","transfer","Une solution de concentration {a} mol/L est diluée de {b} L à {c} L, sans perte de soluté. Donne la concentration finale en mol/L.","Conserver la quantité de soluté : C1 V1 = C2 V2.","A solution at {a} mol/L is diluted from {b} L to {c} L without solute loss. Find final concentration in mol/L.","Conserve solute amount: C1 V1 = C2 V2.","mol/L",lambda a,b:F(a,2),lambda a,b,x:x*(2*b)==a*b),
("biology","population","base","Une population idéale de {a} cellules double exactement {b} fois, sans mortalité. Combien de cellules à la fin ?","Multiplier la population initiale par 2 à chaque doublement ; modèle idéal.","An ideal population of {a} cells doubles exactly {b} times without mortality. How many cells remain?","Multiply the initial population by 2 at each doubling; ideal model.","1",lambda a,b:F(a*2**b),lambda a,b,x:x==a<<b),
("biology","sampling","transfer","Sur {c} cellules observées, {a} présentent un caractère. Quelle proportion exacte présente ce caractère ?","Diviser le nombre observé avec le caractère par l'effectif total ; aucune généralisation.","Of {c} observed cells, {a} show a trait. What exact fraction shows the trait?","Divide the observed trait count by the total; do not generalize.","1",lambda a,b:F(a,a+b),lambda a,b,x:x*(a+b)==a),
("computing","nested_loops","base","Deux boucles imbriquées indépendantes effectuent respectivement {a} et {b} itérations. Le corps interne s'exécute combien de fois ?","Multiplier les nombres d'itérations, sans arrêt anticipé.","Two independent nested loops run {a} and {b} iterations respectively. How many executions of the inner body?","Multiply the iteration counts, assuming no early exit.","1",lambda a,b:F(a*b),lambda a,b,x:x==sum(b for _ in range(a))),
("computing","storage","transfer","Un tableau de {a} éléments occupe {b} octets par élément, sans surcoût. Donne la taille en octets.","Multiplier le nombre d'éléments par leur taille individuelle.","An array of {a} elements uses {b} bytes per element with no overhead. Find its size in bytes.","Multiply element count by bytes per element.","byte",lambda a,b:F(a*b),lambda a,b,x:x//b==a and x%b==0),
("electricity","ohm","base","Une résistance ohmique de {a} ohms est traversée par {b} A. Calcule la tension en V.","Appliquer U = RI pour une résistance idéale.","An ideal {a} ohm resistor carries {b} A. Find voltage in V.","Apply U = RI for an ideal resistor.","V",lambda a,b:F(a*b),lambda a,b,x:x/a==b),
("electricity","power","transfer","Une résistance idéale de {a} ohms est traversée par {b} A en régime constant. Calcule la puissance en W.","Combiner P = UI et U = RI : P = RI².","An ideal {a} ohm resistor carries a steady {b} A. Find power in W.","Combine P = UI and U = RI: P = RI².","W",lambda a,b:F(a*b*b),lambda a,b,x:x/b==a*b),
("engineering","stress","base","Une force axiale uniforme de {a} N agit sur une section de {b} m². Calcule la contrainte moyenne en Pa.","Diviser la force normale par l'aire ; contrainte moyenne seulement.","A uniform axial force of {a} N acts on a cross-section of {b} m². Find mean stress in Pa.","Divide normal force by area; mean stress only.","Pa",lambda a,b:F(a,b),lambda a,b,x:x*b==a),
("engineering","torque","transfer","Une force de {a} N agit perpendiculairement à un bras de levier de {b} m. Calcule le moment en N·m.","Multiplier la force par le bras perpendiculaire.","A {a} N force acts perpendicular to a {b} m lever arm. Find torque in N·m.","Multiply force by perpendicular lever arm.","N·m",lambda a,b:F(a*b),lambda a,b,x:x/b==a),
("experiment","mean","base","Deux mesures d'une même longueur valent {a} et {b} cm. Calcule leur moyenne en cm.","Additionner les mesures puis diviser par deux ; cela ne mesure pas l'incertitude.","Two measurements of the same length are {a} and {b} cm. Find their mean in cm.","Add the measurements then divide by two; this does not quantify uncertainty.","cm",lambda a,b:F(a+b,2),lambda a,b,x:2*x==a+b),
("experiment","range","transfer","Deux mesures d'une même longueur valent {a} et {c} cm. Donne leur étendue en cm.","Soustraire la plus petite mesure de la plus grande ; ce n'est pas une incertitude complète.","Two measurements of the same length are {a} and {c} cm. Find their range in cm.","Subtract the smallest from the largest; this is not complete uncertainty.","cm",lambda a,b:F(b),lambda a,b,x:x+a==a+b),
("pedagogy","mastery_fraction","base","Un élève réussit {a} exercices sur {c}. Donne la proportion exacte de réussite.","Diviser les réussites par le total ; cela ne prouve pas une maîtrise générale.","A learner solves {a} out of {c} exercises. Find the exact success fraction.","Divide successes by total; this does not prove general mastery.","1",lambda a,b:F(a,a+b),lambda a,b,x:x*(a+b)==a),
("pedagogy","gain","transfer","Sur le même ensemble de {c} exercices, un élève passe de {a} à {d} réussites. Calcule le gain de proportion, non en pourcentage.","Soustraire les proportions après et avant ; ne pas inférer une causalité.","On the same set of {c} exercises, a learner improves from {a} to {d} successes. Find the change in fraction, not percent.","Subtract before from after fractions; do not infer causation.","1",lambda a,b:F(1,a+b),lambda a,b,x:x*(a+b)==1),
)

def generate():
    rng=random.Random(SEED)
    splits={"train":[],"validation":[],"transfer":[]}
    seen=set()
    # Distinct numeric ranges; small exponents have their own bounded schedule.
    for split,count,lo,hi in (("train",40,2,20),("validation",10,21,30),("transfer",10,31,40)):
        for domain,family,role,fr,fm,en,em,unit,answer,check in SPECS:
            if (split=="transfer")!=(role=="transfer"):
                continue
            for lang,question,method in (("fr",fr,fm),("en",en,em)):
                produced=0
                attempts=0
                while produced<count:
                    attempts+=1
                    if attempts>10000:
                        raise RuntimeError("Unique template sampling exhausted")
                    a=rng.randint(lo,hi)
                    b=rng.randint(lo,hi)
                    if domain=="logic":
                        # 40 unique train prompts, 10 new validation/transfer values.
                        a=rng.randint(2,41) if split=="train" else rng.randint(42,51)
                    if family=="population":
                        b=rng.randint(2,8)
                    if family=="quadratic_positive":
                        a=rng.randint(31,40)
                    c={"linear":a*b+b,"quadratic_positive":a*a,"dilution":2*b}.get(family,a+b)
                    q=question.format(a=a,b=b,c=c,d=a+1)
                    if q in seen:
                        continue
                    expected=answer(a,b)
                    if not check(a,b,expected):
                        raise RuntimeError("Target invariant failed")
                    row={"domain":domain,"family":family,"language":lang,"split":split,"question":q,
                         "method":method,"expected":str(expected),"unit":unit,"origin":"original_synthetic_template",
                         "independent_semantic_review":False}
                    row["id"]=digest(row)
                    splits[split].append(row)
                    seen.add(q)
                    produced+=1
    return splits

def validate(splits):
    if splits!=generate():
        raise ValueError("Dataset differs from canonical generator")
    counts={k:len(v) for k,v in splits.items()}
    if counts!={"train":800,"validation":200,"transfer":200}:
        raise ValueError("Unexpected dataset size")
    ids=[r["id"] for rows in splits.values() for r in rows]
    if len(ids)!=len(set(ids)):
        raise ValueError("Duplicate identifiers")
    return {"version":VERSION,"seed":SEED,"counts":counts,"domains":{k:dict(Counter(r["domain"] for r in v)) for k,v in splits.items()},
            "corpus_sha256":digest(splits),"external_data_used":False,"independent_semantic_review":False,"training_performed":False}

def evaluate(split,outputs):
    if split not in ("validation","transfer"):
        raise ValueError("Evaluation split required")
    rows=generate()[split]
    if not isinstance(outputs,list) or len(outputs)!=len(rows):
        raise ValueError("Complete output list required")
    found={}
    for output in outputs:
        if not isinstance(output,dict) or set(output)!={"id","answer","unit"} or not all(isinstance(v,str) and len(v)<=200 for v in output.values()) or output["id"] in found:
            raise ValueError("Invalid output record")
        found[output["id"]]=output
    if set(found)!={r["id"] for r in rows}:
        raise ValueError("Wrong task IDs")
    results={}
    for row in rows:
        actual=found[row["id"]]
        try:
            correct=rational(actual["answer"])==rational(row["expected"]) and actual["unit"]==row["unit"]
        except ValueError:
            correct=False
        stats=results.setdefault(row["domain"],{"total":0,"correct":0})
        stats["total"]+=1
        stats["correct"]+=int(correct)
    return {"split":split,"total":len(rows),"correct":sum(x["correct"] for x in results.values()),"domains":results,
            "outputs_sha256":digest(outputs),"method_quality_evaluated":False,"independent_execution_verified":False,"general_intelligence_certified":False}

def export(destination):
    destination=Path(destination)
    if destination.exists():
        raise FileExistsError(destination)
    destination.parent.mkdir(parents=True,exist_ok=True)
    splits=generate()
    manifest=validate(splits)
    hashes={}
    with tempfile.TemporaryDirectory(dir=destination.parent,prefix=".universal-") as temp:
        stage=Path(temp)/"dataset"
        stage.mkdir()
        for split,rows in splits.items():
            if split=="train":
                data=[{"id":r["id"],"domain":r["domain"],"language":r["language"],"prompt":r["question"],
                       "completion":r["method"]+"\n"+r["expected"]+" "+r["unit"]} for r in rows]
            else:
                # Prompts and answers are separate files; never export them as supervised completions.
                data=[{k:r[k] for k in ("id","domain","family","language","question","unit")} for r in rows]
                keys=[{k:r[k] for k in ("id","expected","unit","method")} for r in rows]
                raw="".join(canonical(r)+"\n" for r in keys).encode()
                name=split+"_keys.jsonl"
                (stage/name).write_bytes(raw)
                hashes[name]=hashlib.sha256(raw).hexdigest()
            raw="".join(canonical(r)+"\n" for r in data).encode()
            name=split+".jsonl"
            (stage/name).write_bytes(raw)
            hashes[name]=hashlib.sha256(raw).hexdigest()
        manifest["files_sha256"]=hashes
        (stage/"manifest.json").write_text(json.dumps(manifest,indent=2,ensure_ascii=False),encoding="utf-8")
        stage.rename(destination)
    return manifest

def main():
    p=argparse.ArgumentParser(description=__doc__)
    sub=p.add_subparsers(dest="command",required=True)
    sub.add_parser("export").add_argument("directory",type=Path)
    ev=sub.add_parser("evaluate")
    ev.add_argument("split",choices=("validation","transfer"))
    ev.add_argument("outputs",type=Path)
    a=p.parse_args()
    if a.command=="export":
        result=export(a.directory)
    else:
        with a.outputs.open("rb") as f:
            raw=f.read(2*1024*1024+1)
        if len(raw)>2*1024*1024:
            p.error("Outputs exceed limit")
        result=evaluate(a.split,json.loads(raw))
    print(json.dumps(result,indent=2,ensure_ascii=False))

if __name__=="__main__":
    main()
