"""V5 stage 06: contrastive generalization training, not an evaluation."""
import random
import re
from collections import Counter,defaultdict
from fractions import Fraction
from .sapiens_curriculum import digest
from .sapiens_indexed import quantities,inspect
from .sapiens_v4_cache import canonical
from .sapiens_v4_balanced import normalize
from .sapiens_v5_adaptive import exclusions,validate_new,correct
from .sapiens_v5_science import generate as science,make_row

VERSION="v5-generalization"
SEED=2026121606
VARIANTS=("base","reordered","counterfactual","analogy")
# Each tuple: English base/reordered/analogy, French equivalents, role expression.
SCENARIOS={
 "shared_remainder":(
 "A nursery has {a} seedlings and receives {b} more. It discards {c} damaged seedlings. The remainder is shared equally among {d} gardens. How many seedlings per garden?",
 "Each of {d} gardens receives an equal share. The nursery has {e} doors. From the initial {a} seedlings and the additional {b} seedlings, remove {c} damaged seedlings. How many per garden?",
 "A library adds {b} books to its initial {a} books, removes {c} damaged books and distributes the remainder equally to {d} branches. How many books per branch?",
 "Une pépinière possède {a} plants et en reçoit {b} autres. Elle élimine {c} plants abîmés. Le reste est partagé également entre {d} jardins. Combien de plants par jardin ?",
 "Chacun des {d} jardins reçoit une part égale. La pépinière a {e} portes. Sur les {a} plants initiaux et les {b} plants supplémentaires, retire {c} plants abîmés. Combien par jardin ?",
 "Une bibliothèque ajoute {b} livres à ses {a} livres initiaux, retire {c} livres abîmés et répartit le reste également entre {d} annexes. Combien de livres par annexe ?",
 "(a+b-c)/d",6),
 "net_rate":(
 "A reservoir receives {a} liters per minute and loses {b} liters per minute, both at constant rates, during {c} minutes. It initially contains {d} liters. What is its final volume in liters?",
 "The reservoir starts with {d} liters. During {c} minutes its outlet removes {b} liters per minute and its inlet adds {a} liters per minute. A nearby shed has {e} windows. Find the final volume in liters.",
 "A warehouse starts with {d} crates. For {c} hours, deliveries add {a} crates per hour and dispatch removes {b} crates per hour at constant rates. How many crates remain?",
 "Un réservoir reçoit {a} litres par minute et perd {b} litres par minute, à débits constants, pendant {c} minutes. Il contient initialement {d} litres. Quel est son volume final en litres ?",
 "Le réservoir contient au départ {d} litres. Pendant {c} minutes, la sortie retire {b} litres par minute et l'entrée ajoute {a} litres par minute. Un abri voisin a {e} fenêtres. Calcule le volume final en litres.",
 "Un entrepôt possède initialement {d} caisses. Pendant {c} heures, les livraisons ajoutent {a} caisses par heure et les expéditions retirent {b} caisses par heure à cadences constantes. Combien reste-t-il de caisses ?",
 "(a-b)*c+d",6),
 "weighted_mean":(
 "A first group of {a} items has mean mass {b} grams. A second group of {c} items has mean mass {d} grams. What is the combined mean mass in grams?",
 "The second group has mean mass {d} grams and contains {c} items. The room has {e} lamps. The first group contains {a} items with mean mass {b} grams. Calculate the mean mass of all items in grams.",
 "A first class of {a} pupils has a mean score of {b} points, and a second class of {c} pupils has a mean score of {d} points. What is the combined mean score?",
 "Un premier groupe de {a} objets a une masse moyenne de {b} grammes. Un second groupe de {c} objets a une masse moyenne de {d} grammes. Quelle est la masse moyenne globale en grammes ?",
 "Le second groupe a une masse moyenne de {d} grammes et contient {c} objets. La salle a {e} lampes. Le premier groupe contient {a} objets de masse moyenne {b} grammes. Calcule la masse moyenne de tous les objets en grammes.",
 "Une première classe de {a} élèves a une note moyenne de {b} points, et une seconde classe de {c} élèves une note moyenne de {d} points. Quelle est la moyenne globale ?",
 "(a*b+c*d)/(a+c)",5),
 "discount_fee":(
 "A supplier sells {a} meters of fabric at {b} credits per meter. A discount of {c}% applies to the fabric cost, then a fixed delivery charge of {d} credits is added. What is the total cost in credits?",
 "Delivery costs {d} credits after a {c}% discount on the fabric alone. The store has {e} shelves. The order is for {a} meters at {b} credits per meter. Calculate the total cost in credits.",
 "A client orders {a} hours of machine time at {b} credits per hour. The machine time is discounted by {c}%, then a fixed booking charge of {d} credits is added. What is the total charge?",
 "Un fournisseur vend {a} mètres de tissu à {b} crédits par mètre. Une remise de {c}% s'applique au tissu, puis des frais fixes de livraison de {d} crédits sont ajoutés. Quel est le coût total en crédits ?",
 "La livraison coûte {d} crédits après une remise de {c}% sur le tissu seul. Le magasin a {e} étagères. La commande porte sur {a} mètres à {b} crédits par mètre. Calcule le coût total en crédits.",
 "Un client réserve {a} heures de machine à {b} crédits par heure. Une remise de {c}% s'applique au temps de machine, puis des frais fixes de réservation de {d} crédits sont ajoutés. Quel est le montant total ?",
 "a*b*(100-c)/100+d",5),
}

def oracle(family,values):
    if family not in SCENARIOS or len(values)!=5 or any(type(v) is not int or v<=0 for v in values):raise ValueError("Invalid parameters")
    a,b,c,d,e=map(Fraction,values)
    if family=="shared_remainder":
        if a+b<=c:raise ValueError("No remainder")
        return (a+b-c)/d
    if family=="net_rate":
        if a<=b:raise ValueError("Expected positive net rate")
        return (a-b)*c+d
    if family=="weighted_mean":
        if b==d:raise ValueError("Equal means hide sensitivity")
        return (a*b+c*d)/(a+c)
    if c>=100:raise ValueError("Invalid discount")
    return a*b*(100-c)/100+d

def render(family,template,values):
    q=template.format(**dict(zip("abcde",values)))
    roles=re.findall(r"\{([abcde])\}",template)
    if len(roles)!=len(set(roles)) or not set("abcd").issubset(roles):raise ValueError("Missing quantity roles")
    refs={role:"N"+str(i+1) for i,role in enumerate(roles)}
    if [r["value"] for r in quantities(q)]!=[str(values["abcde".index(role)]) for role in roles]:raise ValueError("Quantity grounding mismatch")
    expr=re.sub(r"[abcd]",lambda m:refs[m[0]],SCENARIOS[family][6])
    result=inspect(expr,q)
    if result["status"]!="candidate" or result["answer"]!=str(oracle(family,values)) or refs.get("e") in result["used_quantities"]:raise ValueError("Incorrect expression or distractor")
    return q,expr

@canonical
def generate():
    held=exclusions()|{normalize(r["prompt"]) for r in science()}
    rng=random.Random(SEED);rows=[]
    for family,templates in SCENARIOS.items():
        for lang,offset in (("en",0),("fr",3)):
            for i in range(templates[7]):
                a=801+40*i+rng.randrange(10)
                b,c,d,e=rng.sample(range(3,30),4)
                # Divisibility not assumed: exact rational answers are supported.
                if family=="shared_remainder":
                    # Discrete objects must be divisible in both base and modified scenarios.
                    a+=(-(a+b-c))%d
                    delta=d
                else:delta=31
                values=(a,b,c,d,e);changed=(a+delta,b,c,d,e)
                group=digest([VERSION,family,lang,values])
                for variant,template,params in (
                    ("base",templates[offset],values),
                    ("reordered",templates[offset+1],values),
                    ("counterfactual",templates[offset+1],changed),
                    ("analogy",templates[offset+2],changed)):
                    q,expr=render(family,template,params)
                    target=str(oracle(family,params))
                    row=make_row("generalization_"+family,lang,group,VARIANTS.index(variant),q,
                        "rational" if variant=="analogy" else "indexed",target if variant=="analogy" else expr,
                        variant=variant,parameters=list(params),expected=target)
                    row["origin"]=VERSION
                    row["id"]=digest({k:v for k,v in row.items() if k!="id"})
                    rows.append(row)
    rng.shuffle(rows)
    prompts=[normalize(r["prompt"]) for r in rows]
    if len(rows)!=176 or len(set(prompts))!=176 or len({r["id"] for r in rows})!=176 or set(prompts)&held:raise ValueError("Corpus overlap or count mismatch")
    return rows

def validate(rows):
    if rows!=generate():raise ValueError("Noncanonical generalization corpus")
    groups=defaultdict(dict);coverage=Counter()
    for r in rows:
        if not correct(r,r["chosen"]):raise ValueError("Wrong target")
        family=r["family"].removeprefix("generalization_")
        if r["expected"]!=str(oracle(family,r["parameters"])):raise ValueError("Wrong oracle target")
        groups[r["group"]][r["variant"]]=r
        coverage[family,r["language"],r["variant"]]+=1
    if len(groups)!=44 or len(coverage)!=32:raise ValueError("Wrong coverage")
    for (family,lang,variant),n in coverage.items():
        if n!=SCENARIOS[family][7]:raise ValueError("Wrong family quota")
    for g in groups.values():
        if set(g)!=set(VARIANTS):raise ValueError("Incomplete contrastive group")
        b,p,c,a=(g[v] for v in VARIANTS)
        if b["parameters"]!=p["parameters"] or b["expected"]!=p["expected"] or b["chosen"]==p["chosen"]:raise ValueError("Broken invariance")
        if c["parameters"][0]<=p["parameters"][0] or c["parameters"][1:]!=p["parameters"][1:] or c["expected"]==p["expected"]:raise ValueError("Broken counterfactual")
        if a["parameters"]!=c["parameters"] or a["expected"]!=c["expected"] or a["kind"]!="rational":raise ValueError("Broken analogy")
    return {"examples":176,"groups":44,"languages":dict(Counter(r["language"] for r in rows)),
            "variants":dict(Counter(r["variant"] for r in rows)),"corpus_sha256":digest(rows),
            "exact_historical_prompt_overlap":0,"training_performed":False,"generalization_verified":False}

@canonical
def corrective_corpus():
    rows=science()+generate()
    validate_new(rows)
    return rows
