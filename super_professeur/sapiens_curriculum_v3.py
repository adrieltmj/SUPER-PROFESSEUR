"""V3 compositional curriculum: contrastive pairs and reordered quantity mentions.

Synthetic development evidence only; not independent qualification.
Historical holdouts remain diagnostic-only.
"""
import json
import random
from collections import Counter
from fractions import Fraction

from .sapiens_curriculum import generate as v1, digest
from .sapiens_curriculum_v2 import generate as v2
from .sapiens_indexed import PROMPT, inspect, quantities

SEED = 20261224
# (language, variant, positive template, negative template, positive plan, negative plan)
# Each row is paired with a question having identical numeric mentions but opposite operation.
PAIRS = {
    "product_adjust": (
        ("en", 0, "{0} cartons cost {1} dollars each. Add a fee of {2} dollars. Final cost?",
         "{0} cartons cost {1} dollars each. Deduct a rebate of {2} dollars. Final cost?", "N1*N2+N3", "N1*N2-N3"),
        ("en", 1, "A fee of {0} dollars applies to an order of {1} cartons priced at {2} dollars each. Total?",
         "A rebate of {0} dollars applies to an order of {1} cartons priced at {2} dollars each. Total?", "N2*N3+N1", "N2*N3-N1"),
        ("en", 2, "A bill lists {0} dollars per crate for {1} crates, then a surcharge of {2} dollars. Amount due?",
         "A bill lists {0} dollars per crate for {1} crates, then a reduction of {2} dollars. Amount due?", "N1*N2+N3", "N1*N2-N3"),
        ("fr", 0, "{0} cartons coûtent {1} dollars chacun. Ajouter {2} dollars de frais. Prix final ?",
         "{0} cartons coûtent {1} dollars chacun. Déduire {2} dollars de remise. Prix final ?", "N1*N2+N3", "N1*N2-N3"),
        ("fr", 1, "Des frais de {0} dollars s'appliquent à une commande de {1} cartons à {2} dollars chacun. Total ?",
         "Une remise de {0} dollars s'applique à une commande de {1} cartons à {2} dollars chacun. Total ?", "N2*N3+N1", "N2*N3-N1"),
        ("fr", 2, "Une facture indique {0} dollars par caisse pour {1} caisses, puis un supplément de {2} dollars. Somme due ?",
         "Une facture indique {0} dollars par caisse pour {1} caisses, puis une réduction de {2} dollars. Somme due ?", "N1*N2+N3", "N1*N2-N3"),
    ),
    "share_adjust": (
        ("en", 0, "Split {0} liters among {1} tanks equally. Add {2} liters to one tank. Its volume?",
         "Split {0} liters among {1} tanks equally. Remove {2} liters from one tank. Its volume?", "N1/N2+N3", "N1/N2-N3"),
        ("en", 1, "For each of {0} equal jars, divide {1} liters among them. Add {2} liters to one jar. Its volume?",
         "For each of {0} equal jars, divide {1} liters among them. Remove {2} liters from one jar. Its volume?", "N2/N1+N3", "N2/N1-N3"),
        ("en", 2, "A vessel gains {0} liters after receiving its equal share of {1} liters divided among {2} vessels. Its final volume?",
         "A vessel loses {0} liters after receiving its equal share of {1} liters divided among {2} vessels. Its final volume?", "N2/N3+N1", "N2/N3-N1"),
        ("fr", 0, "Partager {0} litres entre {1} cuves égales. Ajouter {2} litres à une cuve. Son volume ?",
         "Partager {0} litres entre {1} cuves égales. Retirer {2} litres d'une cuve. Son volume ?", "N1/N2+N3", "N1/N2-N3"),
        ("fr", 1, "Pour remplir {0} bocaux égaux, partager {1} litres entre eux. Ajouter {2} litres à un bocal. Son volume ?",
         "Pour remplir {0} bocaux égaux, partager {1} litres entre eux. Retirer {2} litres d'un bocal. Son volume ?", "N2/N1+N3", "N2/N1-N3"),
        ("fr", 2, "Un récipient gagne {0} litres après avoir reçu sa part égale de {1} litres répartis entre {2} récipients. Volume final ?",
         "Un récipient perd {0} litres après avoir reçu sa part égale de {1} litres répartis entre {2} récipients. Volume final ?", "N2/N3+N1", "N2/N3-N1"),
    ),
}
# Independent arithmetic oracle for each position arrangement.
def oracle(family, variant, values, sign):
    a,b,c = map(Fraction,values)
    if family == "product_adjust":
        return b*c+sign*a if variant == 1 else a*b+sign*c
    if family == "share_adjust":
        if variant == 1:
            return b/a+sign*c
        if variant == 2:
            return b/c+sign*a
        return a/b+sign*c
    raise ValueError("Unknown family")

# Fresh structural holdouts: product then share; sum of two rates.
TRANSFER = (
    ("product_then_share","en","There are {0} trays with {1} rolls each. Share all rolls equally among {2} stalls. Rolls per stall?","N1*N2/N3","N1*(N2+N3)"),
    ("product_then_share","fr","Il y a {0} plateaux de {1} pains chacun. Répartir tous les pains entre {2} stands égaux. Pains par stand ?","N1*N2/N3","N1*(N2+N3)"),
    ("sum_rates","en","A pump delivers {0} liters in {1} minutes and another delivers {2} liters in {3} minutes. Combined liters per minute?","N1/N2+N3/N4","(N1+N3)/(N2+N4)"),
    ("sum_rates","fr","Une pompe fournit {0} litres en {1} minutes et une autre {2} litres en {3} minutes. Débit total en litres par minute ?","N1/N2+N3/N4","(N1+N3)/(N2+N4)"),
)

def row(split,family,language,question,values,chosen,rejected,expected,pair_id=None):
    found=quantities(question)
    if [r["value"] for r in found]!=list(map(str,values)):
        raise ValueError("Quantity order mismatch")
    good,bad=inspect(chosen,question),inspect(rejected,question)
    if good["status"]!="candidate" or good["answer"]!=str(expected):
        raise ValueError("Oracle mismatch")
    if bad["status"]!="candidate" or bad["answer"]==str(expected):
        raise ValueError("Non-discriminating contrast")
    result={"split":split,"family":family,"language":language,"question":question,
            "values":values,"prompt":PROMPT+json.dumps({"question":question,"quantities":found},ensure_ascii=False),
            "chosen":chosen,"rejected":rejected,"expected":str(expected),"rejected_answer":bad["answer"],
            "origin":"original_synthetic_v3","semantic_review":"template_defined_not_independent"}
    if pair_id is not None:
        result["pair_id"]=pair_id
    result["id"]=digest(result)
    return result

def generate():
    previous=v2()
    historical=v1()
    seen={r["question"] for source in (previous,historical) for rows in source.values() for r in rows}
    out={"train":list(previous["train"]),"validation":[],"transfer":[]}
    rng=random.Random(SEED)
    for family,templates in PAIRS.items():
        for lang,variant,plus,minus,positive,negative in templates:
            split="validation" if variant==2 else "train"
            count=12 if split=="validation" else 16
            accepted=0
            for _ in range(100*count):
                if accepted==count:break
                lo=60 if split=="validation" else 5
                hi=90 if split=="validation" else 30
                if family=="share_adjust":
                    # Construct meaningful division and nonnegative subtraction.
                    divisor=rng.randint(2,9)
                    portion=rng.randint(lo,hi)
                    adjust=rng.randint(1,portion-1)
                    vals=[portion*divisor,divisor,adjust] if variant==0 else [divisor,portion*divisor,adjust] if variant==1 else [adjust,portion*divisor,divisor]
                else:
                    vals=[rng.randint(lo,hi) for _ in range(3)]
                p,m=plus.format(*vals),minus.format(*vals)
                if p in seen or m in seen:continue
                eplus,eminus=oracle(family,variant,vals,1),oracle(family,variant,vals,-1)
                if eminus<=0:continue
                pair=digest([family,lang,variant,vals])
                out[split].extend([row(split,family,lang,p,vals,positive,negative,eplus,pair),
                                   row(split,family,lang,m,vals,negative,positive,eminus,pair)])
                seen.update((p,m));accepted+=1
            if accepted!=count:raise RuntimeError("Contrast sampling exhausted")
    for family,lang,template,chosen,rejected in TRANSFER:
        accepted=0
        for _ in range(1200):
            if accepted==12:break
            vals=[rng.randint(40,90) for _ in range(4 if family=="sum_rates" else 3)]
            a,b,c,*rest=map(Fraction,vals)
            expected=a/b+c/rest[0] if rest else a*b/c
            if rest and (a+c)/(b+rest[0])==expected:continue
            q=template.format(*vals)
            if q in seen:continue
            out["transfer"].append(row("transfer",family,lang,q,vals,chosen,rejected,expected))
            seen.add(q);accepted+=1
        if accepted!=12:raise RuntimeError("Transfer sampling exhausted")
    return out

def validate(splits):
    if splits!=generate():raise ValueError("Corpus differs from canonical V3")
    counts={k:len(v) for k,v in splits.items()}
    if counts!={"train":704,"validation":96,"transfer":48}:raise ValueError("Wrong split sizes")
    historical={r["question"] for source in (v1(),v2()) for split in ("validation","transfer") for r in source[split]}
    if historical & {r["question"] for r in splits["train"]}:raise ValueError("Historical holdout contamination")
    rows=[r for group in splits.values() for r in group]
    if len({r["question"] for r in rows})!=len(rows):raise ValueError("Duplicate questions")
    for split in ("train","validation"):
        pairs=Counter(r["pair_id"] for r in splits[split] if "pair_id" in r)
        if not pairs or set(pairs.values())!={2}:raise ValueError("Incomplete contrast pairs")
    return {"version":"compositional-v3","counts":counts,"corpus_sha256":digest(splits),
            "historical_holdout_trained":False,"independent_semantic_review":False,"training_performed":False}
