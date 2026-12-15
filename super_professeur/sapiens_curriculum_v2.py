"""V2 curriculum: compositional arithmetic with fresh synthetic development splits.

Historical validation/transfer questions never become training examples.
These public synthetic development splits are not independent qualification.
"""
import json
import random
from collections import Counter
from fractions import Fraction
from pathlib import Path

from .sapiens_curriculum import generate as original, digest, canonical
from .sapiens_indexed import inspect, quantities, PROMPT

SEED = 20261223
# Each family has two training phrasings and one fresh validation phrasing per language.
FAMILIES = {
    "sum_share": (3, "(N1+N2)/N3", "N1+N2/N3",
        ("A tank receives {0} liters and then {1} liters. Divide the total among {2} containers. Liters per container?",
         "Combine {0} meters of rope with {1} meters and cut into {2} equal pieces. Length of a piece?",
         "Mix {0} liters of water with {1} liters and fill {2} equal vessels. Volume per vessel?"),
        ("Un réservoir reçoit {0} litres puis {1} litres. Répartir le total entre {2} récipients. Volume par récipient ?",
         "On réunit {0} mètres de corde et {1} mètres puis on coupe {2} morceaux égaux. Longueur par morceau ?",
         "On mélange {0} litres d'eau et {1} litres puis on remplit {2} vases égaux. Volume par vase ?")),
    "product_fee": (3, "N1*N2+N3", "N1*(N2+N3)",
        ("Buy {0} packs at {1} dollars each and pay {2} dollars shipping once. Total cost?",
         "Rent {0} machines for {1} dollars each plus a single fee of {2} dollars. Total?",
         "Order {0} tools priced at {1} dollars each with one service charge of {2} dollars. Total cost?"),
        ("On achète {0} lots à {1} dollars chacun et paie {2} dollars de livraison une seule fois. Coût total ?",
         "On loue {0} machines à {1} dollars chacune avec des frais uniques de {2} dollars. Total ?",
         "On commande {0} outils à {1} dollars chacun avec des frais uniques de {2} dollars. Prix total ?")),
    "increase": (2, "N1+N1*N2/100", "N1-N1*N2/100",
        ("A price of {0} dollars increases by {1}%. New price?",
         "A salary of {0} dollars rises by {1}%. New salary?",
         "A budget of {0} dollars is raised by {1}%. Revised budget?"),
        ("Un prix de {0} dollars augmente de {1}%. Nouveau prix ?",
         "Un salaire de {0} dollars augmente de {1}%. Nouveau salaire ?",
         "Un budget de {0} dollars est majoré de {1}%. Nouveau budget ?")),
    "remainder_share": (3, "(N1-N2)/N3", "N1-N2/N3",
        ("From {0} liters remove {1} liters and divide the remainder among {2} tanks. Volume per tank?",
         "Take {0} meters of cable, discard {1} meters and cut the rest into {2} equal lengths. Length per piece?",
         "A vessel holds {0} liters. Drain {1} liters, then distribute the rest among {2} equal containers. Volume each?"),
        ("Sur {0} litres on retire {1} litres et partage le reste entre {2} cuves. Volume par cuve ?",
         "Sur {0} mètres de câble on écarte {1} mètres et coupe le reste en {2} morceaux égaux. Longueur par morceau ?",
         "Un vase contient {0} litres. On retire {1} litres puis répartit le reste entre {2} récipients égaux. Volume par récipient ?")),
    "discount_fee": (3, "N1-N1*N2/100+N3", "N1+N1*N2/100+N3",
        ("A {0} dollar item has a {1}% discount followed by a fixed {2} dollar delivery fee. Final price?",)*3,
        ("Un article à {0} dollars bénéficie de {1}% de remise puis de {2} dollars de frais de livraison. Prix final ?",)*3),
    "difference_products": (4, "N1*N2-N3*N4", "N1*N2+N3*N4",
        ("A factory makes {0} boxes of {1} pieces and ships {2} boxes of {3} pieces from that stock. Pieces remaining?",)*3,
        ("Une usine fabrique {0} boîtes de {1} pièces et expédie {2} boîtes de {3} pièces de ce stock. Pièces restantes ?",)*3),
}
TRAIN_FAMILIES = tuple(FAMILIES)[:4]
TRANSFER_FAMILIES = tuple(FAMILIES)[4:]


def oracle(family, values):
    a, b, *rest = map(Fraction, values)
    if family == "sum_share":
        return (a+b)/rest[0]
    if family == "product_fee":
        return a*b+rest[0]
    if family == "increase":
        return a*(100+b)/100
    if family == "remainder_share":
        return (a-b)/rest[0]
    if family == "discount_fee":
        return a*(100-b)/100+rest[0]
    if family == "difference_products":
        return a*b-rest[0]*rest[1]
    raise ValueError("Unknown family")


def generate():
    old = original()
    seen = {row["question"] for rows in old.values() for row in rows}
    result = {"train": list(old["train"]), "validation": [], "transfer": []}
    rng = random.Random(SEED)
    for split, families, variants, count, bounds in (
        ("train", TRAIN_FAMILIES, (0,1), 16, (2,20)),
        ("validation", TRAIN_FAMILIES, (2,), 6, (25,45)),
        ("transfer", TRANSFER_FAMILIES, (0,), 12, (50,80)),
    ):
        for family in families:
            n, chosen, rejected, en, fr = FAMILIES[family]
            for language, templates in (("en",en),("fr",fr)):
                for variant in variants:
                    accepted = 0
                    for _ in range(count*100):
                        if accepted == count:
                            break
                        values = [rng.randint(*bounds) for _ in range(n)]
                        expected = oracle(family,values)
                        if expected <= 0:
                            continue
                        question = templates[variant].format(*values)
                        if question in seen:
                            continue
                        found = quantities(question)
                        if [r["value"] for r in found] != list(map(str,values)):
                            raise ValueError("Numeric grounding mismatch")
                        good,bad = inspect(chosen,question),inspect(rejected,question)
                        if good["status"] != "candidate" or good["answer"] != str(expected):
                            raise ValueError("Target failed arithmetic oracle")
                        if bad["status"] != "candidate" or bad["answer"] == str(expected):
                            continue
                        row = {"split":split,"family":family,"language":language,
                               "question":question,"values":values,
                               "prompt":PROMPT+json.dumps({"question":question,"quantities":found},ensure_ascii=False),
                               "chosen":chosen,"rejected":rejected,"expected":str(expected),
                               "rejected_answer":bad["answer"],"origin":"original_synthetic_v2",
                               "semantic_review":"template_defined_not_independent"}
                        row["id"] = digest(row)
                        result[split].append(row)
                        seen.add(question)
                        accepted += 1
                    if accepted != count:
                        raise RuntimeError("Sampling exhausted")
    return result


def validate(splits):
    if splits != generate():
        raise ValueError("Corpus differs from reproducible generator")
    counts = {k:len(v) for k,v in splits.items()}
    if counts != {"train":448,"validation":48,"transfer":48}:
        raise ValueError("Unexpected corpus counts")
    rows = [r for group in splits.values() for r in group]
    if len({r["question"] for r in rows}) != len(rows):
        raise ValueError("Duplicate questions")
    if set(r["family"] for r in splits["train"]) & set(TRANSFER_FAMILIES):
        raise ValueError("Transfer family contamination")
    return {"version":"compositional-v2","corpus_sha256":digest(splits),
            "counts":counts,"families":{k:dict(Counter(r["family"] for r in v)) for k,v in splits.items()},
            "historical_holdout_used_for_training":False,
            "independent_semantic_review":False,"training_performed":False}


def export(directory):
    splits = generate()
    manifest = validate(splits)
    directory = Path(directory)
    directory.mkdir(parents=True,exist_ok=True)
    for split,rows in splits.items():
        data = rows if split != "train" else [
            {k:r[k] for k in ("id","prompt","chosen","rejected","family","language")} for r in rows]
        (directory/(split+".jsonl")).write_text("".join(canonical(r)+"\n" for r in data),encoding="utf-8")
    (directory/"manifest.json").write_text(canonical(manifest),encoding="utf-8")
    return manifest
