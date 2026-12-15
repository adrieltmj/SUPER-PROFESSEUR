"""V4 bilingual contrast curriculum with explicit semantic roles.

New synthetic development cases, not a qualification benchmark. Preserve
all V1-V3 evaluation and V4 diagnostic questions. No training on import.
"""
from collections import Counter
from fractions import Fraction
from string import Formatter
import random

from .sapiens_curriculum import generate as v1, digest
from .sapiens_curriculum_v2 import generate as v2
from .sapiens_curriculum_v3 import generate as v3, row
from .sapiens_v4_diagnostic import generate as diagnostics, rows as diagnostic_rows

SEED=20261232
# Semantic roles: a=quantity/total, b=unit price/divisor, c=adjustment.
# Each template has a positive and negative variant with identical numbers.
TEMPLATES={
 ("product_adjust","en"):(
 ("Purchase {a} tickets at {b} dollars apiece; include a booking charge of {c} dollars. Total paid?",
  "Purchase {a} tickets at {b} dollars apiece; subtract a voucher worth {c} dollars. Total paid?"),
 ("A handling fee of {c} dollars is added to {a} desks costing {b} dollars per desk. Bill?",
  "A credit of {c} dollars is deducted from {a} desks costing {b} dollars per desk. Bill?"),
 ("At {b} dollars per lamp, buy {a} lamps and pay {c} dollars extra. Total expense?",
  "At {b} dollars per lamp, buy {a} lamps and save {c} dollars off the bill. Total expense?"),
 ("The invoice adds {c} dollars to the cost of {a} devices at {b} dollars per device. What is owed?",
  "The invoice subtracts {c} dollars from the cost of {a} devices at {b} dollars per device. What is owed?")),
 ("product_adjust","fr"):(
 ("On achète {a} billets à {b} dollars pièce et on paie {c} dollars de réservation. Montant payé ?",
  "On achète {a} billets à {b} dollars pièce et on déduit un bon de {c} dollars. Montant payé ?"),
 ("Des frais de manutention de {c} dollars sont ajoutés au prix de {a} bureaux à {b} dollars pièce. Facture ?",
  "Un avoir de {c} dollars est déduit du prix de {a} bureaux à {b} dollars pièce. Facture ?"),
 ("À {b} dollars la lampe, on achète {a} lampes et paie {c} dollars en supplément. Dépense totale ?",
  "À {b} dollars la lampe, on achète {a} lampes et économise {c} dollars sur la facture. Dépense totale ?"),
 ("La facture ajoute {c} dollars au coût de {a} appareils à {b} dollars chacun. Somme à payer ?",
  "La facture soustrait {c} dollars du coût de {a} appareils à {b} dollars chacun. Somme à payer ?")),
 ("share_adjust","en"):(
 ("Distribute {a} liters equally into {b} drums; pour {c} more liters into a drum. Its final volume?",
  "Distribute {a} liters equally into {b} drums; drain {c} liters from a drum. Its final volume?"),
 ("An extra {c} liters goes into a bucket after {a} liters are shared equally among {b} buckets. Volume of that bucket?",
  "A loss of {c} liters occurs in a bucket after {a} liters are shared equally among {b} buckets. Volume of that bucket?"),
 ("Among {b} identical basins, distribute {a} liters equally, then add {c} liters to a basin. Final volume there?",
  "Among {b} identical basins, distribute {a} liters equally, then remove {c} liters from a basin. Final volume there?"),
 ("After {a} liters have been allocated evenly to {b} bottles, one bottle receives {c} additional liters. Its volume?",
  "After {a} liters have been allocated evenly to {b} bottles, one bottle loses {c} liters. Its volume?")),
 ("share_adjust","fr"):(
 ("On distribue {a} litres également dans {b} fûts puis verse {c} litres de plus dans un fût. Son volume final ?",
  "On distribue {a} litres également dans {b} fûts puis retire {c} litres d'un fût. Son volume final ?"),
 ("Un supplément de {c} litres est versé dans un seau après partage égal de {a} litres entre {b} seaux. Volume de ce seau ?",
  "Une perte de {c} litres survient dans un seau après partage égal de {a} litres entre {b} seaux. Volume de ce seau ?"),
 ("Entre {b} bassines identiques on partage {a} litres équitablement puis ajoute {c} litres à une bassine. Volume final ?",
  "Entre {b} bassines identiques on partage {a} litres équitablement puis retire {c} litres d'une bassine. Volume final ?"),
 ("Après répartition équitable de {a} litres entre {b} bouteilles, une bouteille reçoit {c} litres supplémentaires. Son volume ?",
  "Après répartition équitable de {a} litres entre {b} bouteilles, une bouteille perd {c} litres. Son volume ?")),
}


def render(template,roles,family,sign):
    order=[field for _,field,_,_ in Formatter().parse(template) if field is not None]
    if sorted(order)!=["a","b","c"]:raise ValueError("Invalid role coverage")
    labels={field:"N"+str(i+1) for i,field in enumerate(order)}
    a,b,c=(labels[k] for k in ("a","b","c"))
    base=a+("*" if family=="product_adjust" else "/")+b
    chosen=base+("+" if sign==1 else "-")+c
    rejected=base+("-" if sign==1 else "+")+c
    x,y,z=(Fraction(roles[k]) for k in ("a","b","c"))
    expected=(x*y if family=="product_adjust" else x/y)+sign*z
    return template.format(**roles),[roles[k] for k in order],chosen,rejected,expected


def generate():
    old=v3()
    seen={r["question"] for g in (v1,v2,v3) for rs in g().values() for r in rs}
    seen.update(r["question"] for r in diagnostic_rows(diagnostics()))
    rng=random.Random(SEED)
    out={"train":list(old["train"]),"validation":[]}
    for (family,lang),templates in TEMPLATES.items():
        used=set()
        for variant,(plus,minus) in enumerate(templates):
            split="train" if variant<3 else "validation"
            for magnitude,(lo,hi) in (("small",(5,30)),("large",(60,90))):
                accepted=0
                for _ in range(1000):
                    if accepted==8:break
                    if family=="product_adjust":
                        a,b=rng.randint(lo,hi),rng.randint(lo,hi)
                        c=rng.randint(1,min(a*b-1,hi))
                    else:
                        b=rng.randint(2,9); portion=rng.randint(lo,hi)
                        a=b*portion;c=rng.randint(1,portion-1)
                    if (a,b,c) in used:continue
                    roles={"a":a,"b":b,"c":c}
                    items=[render(template,roles,family,sign)
                           for template,sign in ((plus,1),(minus,-1))]
                    if any(q in seen or exp<=0 for q,_,_,_,exp in items):continue
                    pair=digest(["v4",family,lang,variant,magnitude,roles])
                    for sign,(q,vals,good,bad,exp) in zip((1,-1),items):
                        item=row(split,family,lang,q,vals,good,bad,exp,pair)
                        item.update(origin="original_synthetic_v4",variant=variant,
                                    magnitude=magnitude,semantic_roles=roles,sign=sign)
                        item["id"]=digest({k:v for k,v in item.items() if k!="id"})
                        out[split].append(item);seen.add(q)
                    used.add((a,b,c));accepted+=1
                if accepted!=8:raise RuntimeError("V4 sampling exhausted")
    return out


def validate(splits):
    if splits!=generate():raise ValueError("Noncanonical V4 curriculum")
    counts={k:len(v) for k,v in splits.items()}
    if counts!={"train":1088,"validation":128}:raise ValueError("Unexpected counts")
    additions=[r for r in splits["train"] if r["origin"]=="original_synthetic_v4"]
    cells=Counter((r["family"],r["language"],r["magnitude"],r["variant"],r["sign"])
                  for r in additions)
    if len(cells)!=48 or set(cells.values())!={8}:raise ValueError("Unbalanced additions")
    return {"version":"semantic-role-v4","counts":counts,"new_training_rows":384,
            "corpus_sha256":digest(splits),"old_holdouts_trained":False,
            "diagnostic_trained":False,"independent_semantic_review":False,
            "training_performed":False}
