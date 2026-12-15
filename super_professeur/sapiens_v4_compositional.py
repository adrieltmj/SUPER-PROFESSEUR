"""Training-only compositional arithmetic: intermediate goals and nested operations."""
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
from .sapiens_indexed import PROMPT, quantities, inspect

VERSION = "v4-compositional"
SEED = 2026121514
SCENARIOS = {
    "repair": (
        "A repair uses {a} identical parts costing {b} dollars each. The parts alone receive a {c}% discount. Labor costs {d} dollars and shipping costs {e} dollars.",
        "Une réparation utilise {a} pièces identiques à {b} dollars chacune. Seules les pièces bénéficient d'une remise de {c}%. La main-d'œuvre coûte {d} dollars et la livraison {e} dollars.",
        ("Parts cost before discount?", "Cost of discounted parts plus labor, excluding shipping?", "Total repair cost including shipping?"),
        ("Prix des pièces avant remise ?", "Prix des pièces remisées avec la main-d'œuvre, hors livraison ?", "Coût total de la réparation avec livraison ?"),
        ("a*b", "a*b*(1-c/100)+d", "a*b*(1-c/100)+d+e"),
    ),
    "production": (
        "A machine produces {b} parts per hour for {a} hours, then {d} parts per hour for {c} hours. Exactly {e} parts from the combined production are rejected. There are no pauses.",
        "Une machine produit {b} pièces par heure pendant {a} heures, puis {d} pièces par heure pendant {c} heures. Exactement {e} pièces de la production totale sont rejetées. Il n'y a aucune pause.",
        ("Total parts produced before rejection?", "Number of accepted parts?", "Average accepted parts per operating hour?"),
        ("Nombre total de pièces produites avant rejet ?", "Nombre de pièces acceptées ?", "Nombre moyen de pièces acceptées par heure de fonctionnement ?"),
        ("a*b+c*d", "a*b+c*d-e", "(a*b+c*d-e)/(a+c)"),
    ),
    "successive_change": (
        "A contract has an initial value of {a} dollars. The value increases by {b}%, then the increased value is reduced by {c}%. Finally a fixed fee of {d} dollars is deducted. The contract lasts {e} months.",
        "Un contrat vaut initialement {a} dollars. Sa valeur augmente de {b}%, puis la valeur augmentée est réduite de {c}%. Enfin des frais fixes de {d} dollars sont déduits. Le contrat dure {e} mois.",
        ("Value after the increase only?", "Value after both percentage changes, before the fee?", "Final net value after the fee?"),
        ("Valeur après la seule augmentation ?", "Valeur après les deux variations en pourcentage, avant les frais ?", "Valeur nette finale après les frais ?"),
        ("a*(1+b/100)", "a*(1+b/100)*(1-c/100)", "a*(1+b/100)*(1-c/100)-d"),
    ),
    "weighted_supply": (
        "A cooperative buys {a} kilograms of material at {b} dollars per kilogram and {c} kilograms at {d} dollars per kilogram. An additional fixed transport charge of {e} dollars covers the entire shipment.",
        "Une coopérative achète {a} kilogrammes de matière à {b} dollars le kilogramme et {c} kilogrammes à {d} dollars le kilogramme. Des frais fixes supplémentaires de transport de {e} dollars couvrent tout l'envoi.",
        ("Combined purchase cost excluding transport?", "Total expenditure including transport?", "Average total cost per kilogram including transport?"),
        ("Coût combiné des achats hors transport ?", "Dépense totale transport compris ?", "Coût total moyen par kilogramme transport compris ?"),
        ("a*b+c*d", "a*b+c*d+e", "(a*b+c*d+e)/(a+c)"),
    ),
}

def oracle(family, values):
    if family not in SCENARIOS or len(values) != 5 or any(type(v) is not int or v <= 0 for v in values):
        raise ValueError("Invalid compositional parameters")
    a,b,c,d,e = map(Fraction, values)
    if family == "repair":
        if c >= 100: raise ValueError("Invalid discount")
        parts = a*b
        subtotal = parts*(100-c)/100+d
        return parts, subtotal, subtotal+e
    if family == "production":
        total = a*b+c*d
        if e >= total: raise ValueError("Invalid rejected quantity")
        return total, total-e, (total-e)/(a+c)
    if family == "successive_change":
        if c >= 100: raise ValueError("Invalid reduction")
        increased = a*(100+b)/100
        changed = increased*(100-c)/100
        if changed <= d: raise ValueError("Nonpositive net value")
        return increased, changed, changed-d
    purchase = a*b+c*d
    return purchase, purchase+e, (purchase+e)/(a+c)

def generate():
    historical = {normalize(r["prompt"]) for source in (v1(),v2(),v3(),suites()) for group in source.values() for r in group}
    historical.update(normalize(r["prompt"]) for r in direct_eval()[0]+direct_rows()+balanced()+science()+semantic())
    rng = random.Random(SEED)
    rows = []
    for family,(en,fr,eq,fq,expressions) in SCENARIOS.items():
        for lang,template,questions in (("en",en,eq),("fr",fr,fq)):
            for i in range(4):
                for _ in range(100):
                    a = 200+20*i+rng.randrange(20)
                    b,c,d,e = rng.sample(range(5,40),4)
                    values = (a,b,c,d,e)
                    targets = oracle(family,values)
                    if len(set(targets)) == 3 and min(targets)>0:break
                else:raise RuntimeError("Sampling exhausted")
                context = template.format(**dict(zip("abcde",values)))
                order = re.findall(r"\{([abcde])\}",template)
                refs = {role:"N"+str(j+1) for j,role in enumerate(order)}
                group = digest([VERSION,family,lang,context])
                for task,q in enumerate(questions):
                    question = context+" "+q
                    found = quantities(question)
                    if [r["value"] for r in found] != [str(values["abcde".index(role)]) for role in order]:
                        raise ValueError("Quantity grounding mismatch")
                    chosen = re.sub(r"[abcde]",lambda m:refs[m[0]],expressions[task])
                    rejected = re.sub(r"[abcde]",lambda m:refs[m[0]],expressions[(task+1)%3])
                    good,bad = inspect(chosen,question),inspect(rejected,question)
                    if good["status"]!="candidate" or bad["status"]!="candidate" or good["answer"]!=str(targets[task]) or bad["answer"]==good["answer"]:
                        raise ValueError("Invalid compositional target")
                    ops = len(re.findall(r"[+*/-]",chosen))
                    if not 1<=ops<=8 or (task==2 and ops<3):raise ValueError("Invalid operation depth")
                    row = {"origin":VERSION,"split":"train","family":family,"language":lang,"group":group,"task":task,
                           "question":question,"prompt":PROMPT+json.dumps({"question":question,"quantities":found},ensure_ascii=False),
                           "chosen":chosen,"rejected":rejected,"expected":str(targets[task]),"rejected_answer":bad["answer"],
                           "operations":ops,"parameters":list(values)}
                    row["id"]=digest(row);rows.append(row)
    if len(rows)!=96 or len({r["id"] for r in rows})!=96 or len({normalize(r["prompt"]) for r in rows})!=96 or any(normalize(r["prompt"]) in historical for r in rows):
        raise ValueError("Duplicate or historical overlap")
    random.Random(SEED+1).shuffle(rows)
    return rows

def validate(rows):
    if rows!=generate():raise ValueError("Noncanonical compositional corpus")
    groups=defaultdict(list);coverage=Counter()
    for row in rows:
        groups[row["group"]].append(row)
        coverage[row["family"],row["language"]]+=1
        if str(oracle(row["family"],row["parameters"])[row["task"]])!=row["expected"]:raise ValueError("Wrong reference")
    if len(groups)!=32 or len(coverage)!=8 or set(coverage.values())!={12} or any(sorted(r["task"] for r in g)!=[0,1,2] or len({r["expected"] for r in g})!=3 for g in groups.values()):
        raise ValueError("Incomplete context or unbalanced corpus")
    return {"examples":96,"contexts":32,"contrastive_pairs":96,
            "operations":dict(sorted(Counter(r["operations"] for r in rows).items())),
            "max_operations":max(r["operations"] for r in rows),
            "multi_operation_final_goals":sum(r["task"]==2 for r in rows),
            "languages":dict(Counter(r["language"] for r in rows)),
            "corpus_sha256":digest(rows),"exact_historical_prompt_overlap":0,
            "independent_validation":False,"training_performed":False}

if __name__=="__main__":
    print(json.dumps(validate(generate()),indent=2))
