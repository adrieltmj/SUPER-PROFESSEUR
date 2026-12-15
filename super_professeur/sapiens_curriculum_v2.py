"""V2 original bilingual curriculum: retain training, diversify composition.

Old validation/transfer answers are never training data. New splits are
synthetic engineering tests, not independent private benchmarks.
"""
import argparse
import json
import random
from fractions import Fraction
from pathlib import Path
from collections import Counter
from .sapiens_curriculum import generate as original, digest, canonical
from .sapiens_indexed import inspect, quantities, PROMPT

VERSION = "indexed-composition-v2"
SEED = 20261215
# Formula pairs deliberately contrast grouping or operations.
FAMILIES = {
    "sum_then_scale": ("(N1+N2)*N3", "N1+N2*N3", 3),
    "net_share": ("(N1-N2)/N3", "N1-N2/N3", 3),
    "product_plus_fixed": ("N1*N2+N3", "N1*(N2+N3)", 3),
    "product_difference": ("N1*N2-N3*N4", "(N1-N3)*(N2-N4)", 4),
    "ratio_of_sums": ("(N1+N2)/(N3+N4)", "N1+N2/(N3+N4)", 4),
    "net_product_share": ("(N1*N2-N3)/N4", "N1*N2-N3/N4", 4),
}
TRAIN = tuple(FAMILIES)[:4]
TRANSFER = tuple(FAMILIES)[4:]
# Two training phrasings, one validation phrasing per language.
T = {
 "sum_then_scale": {
  "en": ("Each kit contains {0} blue and {1} red beads. Make {2} kits. Total beads?",
         "Each tray has {0} apples and {1} pears. Fill {2} trays. Total fruit?",
         "A pack contains {0} pens and {1} pencils. Assemble {2} packs. Total objects?"),
  "fr": ("Chaque kit contient {0} perles bleues et {1} rouges. Fabrique {2} kits. Total de perles ?",
         "Chaque plateau contient {0} pommes et {1} poires. Remplis {2} plateaux. Total de fruits ?",
         "Un lot contient {0} stylos et {1} crayons. Assemble {2} lots. Total des objets ?")},
 "net_share": {
  "en": ("Start with {0} liters, remove {1} liters, then share equally across {2} tanks. Liters per tank?",
         "A stock of {0} meters loses {1} meters. Split the rest into {2} equal pieces. Length per piece?",
         "From {0} kilograms subtract {1} kilograms, then distribute the remainder among {2} sacks. Mass per sack?"),
  "fr": ("Sur {0} litres, retire {1} litres puis répartis le reste dans {2} réservoirs égaux. Volume par réservoir ?",
         "Un stock de {0} mètres perd {1} mètres. Coupe le reste en {2} parts égales. Longueur par part ?",
         "De {0} kilogrammes, retire {1} kilogrammes et partage le reste entre {2} sacs. Masse par sac ?")},
 "product_plus_fixed": {
  "en": ("Buy {0} bundles of {1} screws each and {2} loose screws. Total screws?",
         "Assemble {0} racks holding {1} books each, then add {2} separate books. Total books?",
         "A factory packs {0} crates of {1} parts each and adds {2} unpacked parts. Total parts?"),
  "fr": ("Achète {0} lots de {1} vis chacun et {2} vis à l'unité. Total de vis ?",
         "Monte {0} rayons de {1} livres chacun puis ajoute {2} livres séparés. Total de livres ?",
         "Une usine prépare {0} caisses de {1} pièces chacune puis ajoute {2} pièces en vrac. Total de pièces ?")},
 "product_difference": {
  "en": ("Receive {0} boxes of {1} bolts and ship {2} boxes of {3} bolts. Net bolt change?",
         "Produce {0} batches of {1} items, reject {2} batches of {3} items from that stock. Remaining items?",
         "Deliveries bring {0} crates of {1} bottles and withdrawals remove {2} crates of {3} bottles. Net bottles gained?"),
  "fr": ("Reçois {0} boîtes de {1} boulons et expédie {2} boîtes de {3} boulons. Variation nette de boulons ?",
         "Produis {0} lots de {1} pièces puis retire du stock {2} lots de {3} pièces. Pièces restantes ?",
         "Les livraisons apportent {0} caisses de {1} bouteilles et les retraits enlèvent {2} caisses de {3} bouteilles. Gain net ?")},
 "ratio_of_sums": {
  "en": ("Pool {0} and {1} liters of water and divide equally among {2} large and {3} small containers, each receiving the same volume. Liters per container?",),
  "fr": ("Mélange {0} et {1} litres d'eau puis partage également entre {2} grands et {3} petits récipients, tous recevant le même volume. Litres par récipient ?",)},
 "net_product_share": {
  "en": ("Fill {0} tanks with {1} liters each, drain {2} liters total, and divide the remainder equally among {3} new tanks. Liters per new tank?",),
  "fr": ("Remplis {0} cuves de {1} litres chacune, retire {2} litres au total et partage le reste entre {3} nouvelles cuves. Litres par nouvelle cuve ?",)},
}

def oracle(family, values):
    a, b, *rest = map(Fraction, values)
    c = rest[0]
    if family == "sum_then_scale": return a*c+b*c
    if family == "net_share": return a/c-b/c
    if family == "product_plus_fixed": return a*b+c
    d = rest[1]
    if family == "product_difference": return a*b-c*d
    if family == "ratio_of_sums": return (a+b)/(c+d)
    if family == "net_product_share": return a*b/d-c/d
    raise ValueError("Unknown family")

def generate():
    old = original()
    rows = {"train": list(old["train"]), "validation": [], "transfer": []}
    seen = {r["question"] for group in old.values() for r in group}
    rng = random.Random(SEED)
    for split, families, count, lo, hi in (
        ("train", TRAIN, 24, 60, 89),
        ("validation", TRAIN, 6, 91, 119),
        ("transfer", TRANSFER, 12, 121, 149),
    ):
        for family in families:
            good, bad, n = FAMILIES[family]
            for lang in ("en", "fr"):
                accepted = 0
                for _ in range(count*200):
                    if accepted == count: break
                    v = [rng.randint(lo, hi) for _ in range(n)]
                    if family == "net_share" and v[0] <= v[1]: continue
                    if family == "product_difference" and v[0]*v[1] <= v[2]*v[3]: continue
                    variant = accepted % 2 if split == "train" else 2 if split == "validation" else 0
                    q = T[family][lang][variant].format(*v)
                    if q in seen: continue
                    target = oracle(family, v)
                    found = quantities(q)
                    if [r["value"] for r in found] != list(map(str, v)):
                        raise ValueError("Quantity mismatch")
                    a, b = inspect(good, q), inspect(bad, q)
                    if a["status"] != "candidate" or not a["arithmetic_checked"] or a["answer"] != str(target):
                        raise ValueError("Oracle mismatch")
                    if b["status"] != "candidate" or b["answer"] == str(target): continue
                    row = {"split": split, "family": family, "language": lang,
                           "question": q, "values": v,
                           "prompt": PROMPT+json.dumps({"question": q, "quantities": found}, ensure_ascii=False),
                           "chosen": good, "rejected": bad, "expected": str(target),
                           "rejected_answer": b["answer"], "origin": VERSION,
                           "semantic_review": "template_defined_not_independent"}
                    row["id"] = digest(row)
                    rows[split].append(row)
                    seen.add(q)
                    accepted += 1
                if accepted != count: raise RuntimeError("Sampling exhausted")
    return rows

def validate(splits):
    if splits != generate(): raise ValueError("Corpus differs from deterministic generator")
    old = original()
    old_eval = {r["question"] for k in ("validation", "transfer") for r in old[k]}
    seen, ids = set(), set()
    for split, rows in splits.items():
        for r in rows:
            if r["split"] != split or r["id"] in ids or r["question"] in seen or r["question"] in old_eval:
                raise ValueError("Split contamination or duplicate")
            if r["id"] != digest({k:v for k,v in r.items() if k != "id"}):
                raise ValueError("Record digest mismatch")
            seen.add(r["question"]); ids.add(r["id"])
    if splits["train"][:192] != old["train"]: raise ValueError("Original training rows changed")
    counts = {k:len(v) for k,v in splits.items()}
    if counts != {"train":384,"validation":48,"transfer":48}: raise ValueError("Unexpected counts")
    return {"version": VERSION, "seed": SEED, "counts": counts,
            "families": {k:dict(Counter(r["family"] for r in v)) for k,v in splits.items()},
            "languages": {k:dict(Counter(r["language"] for r in v)) for k,v in splits.items()},
            "corpus_sha256": digest(splits), "old_evaluation_rows_used": 0,
            "independent_semantic_review": False, "training_performed": False}

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--output", type=Path, required=True)
    a = p.parse_args()
    splits = generate()
    manifest = validate(splits)
    a.output.mkdir(parents=True, exist_ok=False)
    for k, rows in splits.items():
        with (a.output/(k+".jsonl")).open("x", encoding="utf-8") as f:
            for r in rows: f.write(canonical(r)+"\n")
    with (a.output/"manifest.json").open("x", encoding="utf-8") as f:
        json.dump(manifest, f, indent=2)
    print(json.dumps(manifest, indent=2))
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
