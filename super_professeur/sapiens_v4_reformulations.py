"""V4 training-only robustness: paraphrase invariance and counterfactual sensitivity."""
import json
import random
import re
from collections import Counter, defaultdict
from fractions import Fraction
from .sapiens_curriculum import digest, generate as v1
from .sapiens_curriculum_v2 import generate as v2
from .sapiens_curriculum_v3 import generate as v3
from .sapiens_v3_evaluation import suites
from .sapiens_multidisciplinary import generate as direct_eval
from .sapiens_multidisciplinary_training import direct_rows
from .sapiens_v4_balanced import generate as balanced, normalize
from .sapiens_v4_science import generate as science
from .sapiens_v4_semantic import generate as semantic
from .sapiens_v4_compositional import generate as compositional
from .sapiens_indexed import PROMPT, quantities, inspect

VERSION = "v4-reformulations"
SEED = 2026121515
VARIANTS = ("base", "paraphrase", "counterfactual")
SCENARIOS = {
    "printing": (
        "A printing machine makes {a} sheets per minute for {b} minutes. Exactly {c} sheets are discarded. How many usable sheets are produced?",
        "Of the sheets made, {c} are unusable. The workshop has {d} chairs. The machine runs for {b} minutes at a constant rate of {a} sheets per minute. Find the usable sheet count.",
        "Une imprimante produit {a} feuilles par minute pendant {b} minutes. Exactement {c} feuilles sont jetées. Combien de feuilles utilisables sont produites ?",
        "Parmi les feuilles produites, {c} sont inutilisables. L'atelier compte {d} chaises. La machine fonctionne {b} minutes à raison de {a} feuilles par minute. Calcule le nombre de feuilles utilisables.",
        "a*b-c",
    ),
    "heating": (
        "A material starts at {a} degrees Celsius. Its temperature increases by {b} degrees and then decreases by {c} degrees. What is its final temperature in degrees Celsius?",
        "The final cooling step lowers the temperature by {c} degrees. The laboratory has {d} doors. Before cooling, the material at an initial {a} degrees Celsius is heated by {b} degrees. Find its final temperature in degrees Celsius.",
        "Un matériau est initialement à {a} degrés Celsius. Sa température augmente de {b} degrés puis diminue de {c} degrés. Quelle est sa température finale en degrés Celsius ?",
        "Le refroidissement final abaisse la température de {c} degrés. Le laboratoire compte {d} portes. Avant ce refroidissement, le matériau initialement à {a} degrés Celsius est chauffé de {b} degrés. Calcule sa température finale en degrés Celsius.",
        "a+b-c",
    ),
    "cable": (
        "A cable roll contains {a} meters. A technician removes {b} meters, then cuts all the remaining cable into {c} pieces of equal length. What is each piece's length in meters?",
        "All {c} final pieces have identical lengths. The room has {d} lights. They are cut from the remainder of a {a} meter cable roll after {b} meters are removed. Determine the length of a final piece in meters.",
        "Une bobine contient {a} mètres de câble. Un technicien retire {b} mètres puis découpe tout le câble restant en {c} morceaux égaux. Quelle est la longueur de chaque morceau en mètres ?",
        "Les {c} morceaux finaux sont de longueur identique. La pièce compte {d} lampes. Ils sont découpés dans le reste d'une bobine de {a} mètres après retrait de {b} mètres. Détermine la longueur d'un morceau en mètres.",
        "(a-b)/c",
    ),
    "machine_energy": (
        "A device consumes {a} watts during {b} seconds. A second device consumes {c} watts during the same duration. How much energy do they consume together in joules?",
        "For {b} seconds, both devices operate simultaneously at constant power. The laboratory contains {d} desks. One device consumes {c} watts and the other {a} watts. Calculate their combined energy consumption in joules.",
        "Un appareil consomme {a} watts pendant {b} secondes. Un second appareil consomme {c} watts pendant la même durée. Quelle énergie consomment-ils ensemble en joules ?",
        "Pendant {b} secondes, les deux appareils fonctionnent simultanément à puissance constante. Le laboratoire contient {d} bureaux. Un appareil consomme {c} watts et l'autre {a} watts. Calcule leur consommation énergétique totale en joules.",
        "(a+c)*b",
    ),
}

def oracle(family, values):
    if family not in SCENARIOS or len(values)!=4 or any(type(v) is not int or v<=0 for v in values):
        raise ValueError("Invalid robustness parameters")
    a,b,c,d=map(Fraction,values)
    if family=="printing":answer=a*b-c
    elif family=="heating":answer=a+b-c
    elif family=="cable":answer=(a-b)/c
    else:answer=(a+c)*b
    if answer<=0:raise ValueError("Invalid nonpositive target")
    return answer

def render(family, template, values):
    question=template.format(**dict(zip("abcd",values)))
    order=re.findall(r"\{([abcd])\}",template)
    if len(set(order))!=len(order) or not set("abc").issubset(order):
        raise ValueError("Unexpected quantity roles")
    refs={role:"N"+str(i+1) for i,role in enumerate(order)}
    found=quantities(question)
    if [r["value"] for r in found]!=[str(values["abcd".index(role)]) for role in order]:
        raise ValueError("Wrong quantity grounding")
    expression=re.sub(r"[abc]",lambda m:refs[m[0]],SCENARIOS[family][4])
    check=inspect(expression,question)
    if check["status"]!="candidate" or check["answer"]!=str(oracle(family,values)):
        raise ValueError("Invalid expression target")
    if "d" in refs and refs["d"] in check["used_quantities"]:
        raise ValueError("Distractor used")
    return question,found,expression

def generate():
    historical={normalize(r["prompt"]) for source in (v1(),v2(),v3(),suites()) for rows in source.values() for r in rows}
    historical.update(normalize(r["prompt"]) for r in direct_eval()[0]+direct_rows()+balanced()+science()+semantic()+compositional())
    rng=random.Random(SEED);rows=[]
    for family,templates in SCENARIOS.items():
        for lang,offset in (("en",0),("fr",2)):
            for i in range(4):
                # Disjoint first-quantity ranges, including the counterfactual.
                a=600+40*i+rng.randrange(10)
                b,c,d=rng.sample(range(6,55),3)
                values=(a,b,c,d)
                modified=(a+17,b,c,d)
                group=digest([VERSION,family,lang,values])
                for variant,template,params in (
                    ("base",templates[offset],values),
                    ("paraphrase",templates[offset+1],values),
                    ("counterfactual",templates[offset+1],modified),
                ):
                    q,found,chosen=render(family,template,params)
                    row={"origin":VERSION,"split":"train","family":family,"language":lang,"group":group,
                         "variant":variant,"question":q,"prompt":PROMPT+json.dumps({"question":q,"quantities":found},ensure_ascii=False),
                         "chosen":chosen,"expected":str(oracle(family,params)),"parameters":list(params)}
                    row["id"]=digest(row);rows.append(row)
    if len(rows)!=96 or len({r["id"] for r in rows})!=96 or len({normalize(r["prompt"]) for r in rows})!=96 or any(normalize(r["prompt"]) in historical for r in rows):
        raise ValueError("Duplicate or historical prompt overlap")
    random.Random(SEED+1).shuffle(rows)
    return rows

def validate(rows):
    if rows!=generate():raise ValueError("Noncanonical robustness corpus")
    groups=defaultdict(dict);coverage=Counter()
    for r in rows:
        if r["variant"] in groups[r["group"]]:raise ValueError("Duplicate variant")
        groups[r["group"]][r["variant"]]=r
        coverage[r["family"],r["language"],r["variant"]]+=1
        if str(oracle(r["family"],r["parameters"]))!=r["expected"]:raise ValueError("Invalid target")
    if len(groups)!=32 or len(coverage)!=24 or set(coverage.values())!={4}:
        raise ValueError("Unbalanced robustness corpus")
    for g in groups.values():
        if set(g)!=set(VARIANTS):raise ValueError("Incomplete group")
        b,p,c=(g[v] for v in VARIANTS)
        if b["parameters"]!=p["parameters"] or b["expected"]!=p["expected"] or c["expected"]==p["expected"]:
            raise ValueError("Broken invariance or counterfactual")
        if c["parameters"][0]!=p["parameters"][0]+17 or c["parameters"][1:]!=p["parameters"][1:]:
            raise ValueError("Multiple or wrong counterfactual changes")
        if b["chosen"]==p["chosen"]:raise ValueError("Reordered references must change")
    return {"examples":96,"groups":32,"variants":dict(Counter(r["variant"] for r in rows)),
            "languages":dict(Counter(r["language"] for r in rows)),
            "corpus_sha256":digest(rows),"exact_historical_prompt_overlap":0,
            "independent_semantic_review":False,"training_performed":False}

if __name__=="__main__":
    print(json.dumps(validate(generate()),indent=2))
