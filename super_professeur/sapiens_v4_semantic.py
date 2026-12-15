"""Training-only semantic target selection with irrelevant quantities."""
import json
import random
import re
from collections import Counter,defaultdict
from fractions import Fraction
from .sapiens_curriculum import digest,generate as v1
from .sapiens_curriculum_v2 import generate as v2
from .sapiens_curriculum_v3 import generate as v3
from .sapiens_v3_evaluation import suites
from .sapiens_multidisciplinary import generate as direct_eval
from .sapiens_multidisciplinary_training import direct_rows
from .sapiens_v4_balanced import generate as balanced,normalize
from .sapiens_v4_science import generate as science
from .sapiens_indexed import PROMPT,quantities,inspect

VERSION="v4-semantic-targets"
SEED=2026121513
# Context clauses identify distinct semantic roles. The fourth value is irrelevant.
SCENARIOS={
 "budget":(
 ("A project starts with {a} dollars.","It receives an additional grant of {b} dollars.","It pays {c} dollars for supplies.","The project has {d} volunteers."),
 ("Un projet dispose au départ de {a} dollars.","Il reçoit une subvention supplémentaire de {b} dollars.","Il dépense {c} dollars en fournitures.","Le projet compte {d} bénévoles."),
 ("Available funding before paying for supplies?","Funding left after paying for supplies?","Funding that would remain after paying for supplies without the grant?"),
 ("Financement disponible avant l'achat des fournitures ?","Financement restant après l'achat des fournitures ?","Financement qui resterait après l'achat sans la subvention ?"),
 ("a+b","a+b-c","a-c"),
 ("funding_before_expense","funding_remaining","funding_without_grant")),
 "workday":(
 ("A technician works {a} minutes in the morning.","The technician works {b} minutes in the afternoon.","There is a break of {c} minutes between the sessions.","The workshop has {d} windows."),
 ("Un technicien travaille {a} minutes le matin.","Il travaille {b} minutes l'après-midi.","Une pause de {c} minutes sépare les deux sessions.","L'atelier compte {d} fenêtres."),
 ("Total active working time in minutes?","Total time from the start of the morning session to the end of the afternoon session, including the break?","How much longer is the morning work session than the afternoon one, in minutes?"),
 ("Durée totale de travail actif en minutes ?","Durée entre le début du travail le matin et la fin du travail l'après-midi, pause comprise ?","De combien de minutes la session du matin dépasse-t-elle celle de l'après-midi ?"),
 ("a+b","a+b+c","a-b"),
 ("active_duration","elapsed_duration","session_difference")),
 "shipping":(
 ("An order contains {a} packages.","The carrier charges {b} dollars for each package.","A fixed handling fee is {c} dollars.","The delivery vehicle has {d} seats."),
 ("Une commande comporte {a} colis.","Le transporteur facture {b} dollars par colis.","Les frais fixes de manutention valent {c} dollars.","Le véhicule de livraison compte {d} sièges."),
 ("Total variable charge without handling?","Total charge including handling?","By how much does the variable charge exceed the handling fee?"),
 ("Montant des frais variables hors manutention ?","Montant total avec manutention ?","De combien les frais variables dépassent-ils les frais de manutention ?"),
 ("a*b","a*b+c","a*b-c"),
 ("variable_charge","total_charge","charge_difference")),
 "blend":(
 ("A supplier mixes {a} kilograms of one grain with {b} kilograms of another grain.","The mixture is sold at {c} dollars per kilogram.","The storeroom has {d} shelves."),
 ("Un fournisseur mélange {a} kilogrammes d'une céréale et {b} kilogrammes d'une autre céréale.","Le mélange est vendu à {c} dollars par kilogramme.","Le magasin compte {d} étagères."),
 ("Combined mass in kilograms?","Revenue if all the mixture is sold?","Revenue attributable to the mass of the first grain at the mixture's unit price?"),
 ("Masse totale en kilogrammes ?","Recette si tout le mélange est vendu ?","Recette attribuable à la masse de la première céréale au prix unitaire du mélange ?"),
 ("a+b","(a+b)*c","a*c"),
 ("combined_mass","total_revenue","first_grain_revenue"))
}

def oracle(family,values):
    a,b,c,d=map(Fraction,values)
    if family=="budget":return a+b,a+b-c,a-c
    if family=="workday":return a+b,a+b+c,a-b
    if family=="shipping":return a*b,a*b+c,a*b-c
    if family=="blend":return a+b,(a+b)*c,a*c
    raise ValueError("Unknown family")

def generate():
    held={normalize(r["prompt"]) for source in (v1(),v2(),v3(),suites()) for rows in source.values() for r in rows}
    held.update(normalize(r["prompt"]) for r in direct_eval()[0]+direct_rows()+balanced()+science())
    rng=random.Random(SEED);rows=[]
    for family,(en,fr,eq,fq,expressions,goals) in SCENARIOS.items():
        for lang,clauses,questions in (("en",en,eq),("fr",fr,fq)):
            for i in range(4):
                # Unique primary quantity per context. Other roles drawn independently.
                a=100+10*i+rng.randrange(10)
                b,c,d=rng.sample(range(5,90),3)
                values=(a,b,c,d)
                targets=oracle(family,values)
                if len(set(targets))!=3 or min(targets)<=0:raise ValueError("Ambiguous generated target")
                parts=list(clauses);rng.shuffle(parts)
                template=" ".join(parts)
                order=re.findall(r"\{([abcd])\}",template)
                mapping={role:"N"+str(j+1) for j,role in enumerate(order)}
                context=template.format(**dict(zip("abcd",values)))
                group=digest([VERSION,family,lang,context])
                for task,q in enumerate(questions):
                    question=context+" "+q
                    found=quantities(question)
                    if [r["value"] for r in found]!=[str(values["abcd".index(role)]) for role in order]:raise ValueError("Quantity grounding mismatch")
                    expression=re.sub(r"[abcd]",lambda m:mapping[m[0]],expressions[task])
                    negative=re.sub(r"[abcd]",lambda m:mapping[m[0]],expressions[(task+1)%3])
                    correct,wrong=inspect(expression,question),inspect(negative,question)
                    if correct["status"]!="candidate" or wrong["status"]!="candidate" or correct["answer"]!=str(targets[task]) or wrong["answer"]==correct["answer"]:raise ValueError("Invalid semantic supervision")
                    row={"origin":VERSION,"split":"train","family":family,"language":lang,"group":group,"task":task,
                         "goal":goals[task],"question":question,"prompt":PROMPT+json.dumps({"question":question,"quantities":found},ensure_ascii=False),
                         "chosen":expression,"expected":str(targets[task]),"rejected":negative,"rejected_answer":wrong["answer"],
                         "required_quantities":sorted(set(re.findall(r"N[0-9]+",expression))),
                         "distractor_quantity":mapping["d"]}
                    row["id"]=digest(row);rows.append(row)
    if len(rows)!=96 or len({r["id"] for r in rows})!=96 or len({normalize(r["prompt"]) for r in rows})!=96 or any(normalize(r["prompt"]) in held for r in rows):raise ValueError("Duplicate or historical overlap")
    random.Random(SEED+1).shuffle(rows)
    return rows

def validate(rows):
    if rows!=generate():raise ValueError("Noncanonical semantic corpus")
    groups=defaultdict(list);coverage=Counter()
    for r in rows:
        groups[r["group"]].append(r);coverage[r["family"],r["language"]]+=1
        if r["distractor_quantity"] in r["required_quantities"] or r["required_quantities"]!=sorted(set(re.findall(r"N[0-9]+",r["chosen"]))):raise ValueError("Invalid role selection")
    if len(groups)!=32 or len(coverage)!=8 or set(coverage.values())!={12} or any(sorted(r["task"] for r in g)!=[0,1,2] or len({r["expected"] for r in g})!=3 for g in groups.values()):raise ValueError("Unbalanced semantic corpus")
    return {"examples":96,"contexts":32,"contrastive_pairs":96,"families":dict(Counter(r["family"] for r in rows)),
            "languages":dict(Counter(r["language"] for r in rows)),"corpus_sha256":digest(rows),
            "exact_historical_prompt_overlap":0,"independent_semantic_review":False,"training_performed":False}

if __name__=="__main__":
    print(json.dumps(validate(generate()),indent=2))
