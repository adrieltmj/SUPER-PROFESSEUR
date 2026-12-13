"""Original, reproducible supervised curriculum for grounded arithmetic plans.

No GSM8K data, model outputs or personal records enter this generator. The
held-out families measure structural transfer only, not general intelligence.
"""
import argparse
import hashlib
import json
import random
from collections import Counter
from fractions import Fraction
from pathlib import Path
from .sapiens_indexed import inspect,quantities,PROMPT

VERSION="indexed-curriculum-v1"
SEED=20261221
FAMILIES={
 "sum":(2,"N1+N2","N1*N2"),
 "difference":(2,"N1-N2","N2-N1"),
 "product":(2,"N1*N2","N1+N2"),
 "share":(2,"N1/N2","N2/N1"),
 "inventory":(3,"N1*N2-N3","N1*N2+N3"),
 "discount":(2,"N1-N1*N2/100","N1+N1*N2/100"),
 "two_lots":(4,"N1*N2+N3*N4","N1*N2-N3*N4"),
 "rate_then_add":(3,"N1/N2+N3","N1*N2+N3")
}
TRAIN_FAMILIES=tuple(FAMILIES)[:6]
TRANSFER_FAMILIES=tuple(FAMILIES)[6:]
# Templates preserve quantity order. Different wording in validation.
TEMPLATES={
 "sum":(("A shelf holds {0} books. Another holds {1}. How many books in all?",
         "There are {0} notebooks in one drawer and {1} in another. Find the total."),
        ("Une étagère contient {0} livres. Une autre en contient {1}. Quel est le total ?",
         "Un tiroir contient {0} cahiers et un autre {1}. Combien y en a-t-il au total ?")),
 "difference":(("A store has {0} lamps and sells {1}. How many remain?",
                "Of {0} pencils, {1} are given away. Find the remaining count."),
               ("Un magasin possède {0} lampes et en vend {1}. Combien en reste-t-il ?",
                "Parmi {0} crayons, on en distribue {1}. Combien restent disponibles ?")),
 "product":(("There are {0} bags with {1} marbles in each. How many marbles are there?",
             "A workshop makes {0} identical packs containing {1} screws each. Find the total."),
            ("Il y a {0} sachets contenant chacun {1} billes. Combien de billes y a-t-il ?",
             "Un atelier produit {0} lots de {1} vis chacun. Quel est le total ?")),
 "share":(("Divide {0} liters equally among {1} containers. How many liters per container?",
           "A total of {0} meters of ribbon is cut into {1} equal pieces. Find each length."),
          ("On répartit {0} litres entre {1} récipients de façon égale. Quel volume par récipient ?",
           "Un ruban de {0} mètres est découpé en {1} morceaux égaux. Quelle est leur longueur ?")),
 "inventory":(("There are {0} boxes of {1} apples each. Remove {2} apples. How many remain?",
               "A depot receives {0} crates of {1} oranges each and gives away {2} oranges. Find the remainder."),
              ("On a {0} caisses de {1} pommes chacune. On retire {2} pommes. Combien en reste-t-il ?",
               "Un dépôt reçoit {0} paniers de {1} oranges chacun puis donne {2} oranges. Quel est le reste ?")),
 "discount":(("A coat costs {0} dollars before a {1}% discount. What is the discounted price?",
              "A ticket originally costs {0} dollars. The seller reduces the price by {1}%. Find the new price."),
             ("Un manteau coûte {0} dollars avant une réduction de {1}%. Quel est son nouveau prix ?",
              "Un billet coûte initialement {0} dollars. Le vendeur applique une remise de {1}%. Quel prix payer ?")),
 "two_lots":(("Buy {0} boxes of {1} pens each and {2} boxes of {3} pens each. Find the total number of pens.",)*2,
             ("On achète {0} boîtes de {1} stylos chacune puis {2} boîtes de {3} stylos chacune. Quel est le total ?",)*2),
 "rate_then_add":(("Divide {0} liters equally among {1} tanks. Add {2} liters to one tank. Find its new volume.",)*2,
                  ("On partage {0} litres entre {1} réservoirs égaux. On ajoute {2} litres à un réservoir. Quel est son volume final ?",)*2)
}

def oracle(family,values):
    a,b,*rest=map(Fraction,values)
    if family=="sum":return a+b
    if family=="difference":return a-b
    if family=="product":return a*b
    if family=="share":return a/b
    if family=="inventory":return a*b-rest[0]
    if family=="discount":return a*(100-b)/100
    if family=="two_lots":return a*b+rest[0]*rest[1]
    if family=="rate_then_add":return a/b+rest[0]
    raise ValueError("Unknown family")

def canonical(value):
    return json.dumps(value,ensure_ascii=False,sort_keys=True,separators=(",",":"))

def digest(value):
    return hashlib.sha256(canonical(value).encode()).hexdigest()

def generate():
    rng=random.Random(SEED);result={};seen=set()
    for split,families,count,lo,hi,variant in (
        ("train",TRAIN_FAMILIES,16,2,19,0),
        ("validation",TRAIN_FAMILIES,4,21,35,1),
        ("transfer",TRANSFER_FAMILIES,12,41,55,0)):
        rows=[]
        for family in families:
            n,chosen,rejected=FAMILIES[family]
            for lang,li in (("en",0),("fr",1)):
                generated=0;attempts=0
                while generated<count:
                    attempts+=1
                    if attempts>count*100:raise RuntimeError("Sampling exhausted")
                    v=[rng.randint(lo,hi) for _ in range(n)]
                    if family=="difference" and v[0]<=v[1]:continue
                    if family=="share" and v[0]==v[1]:continue
                    if family=="inventory" and v[0]*v[1]<=v[2]:continue
                    q=TEMPLATES[family][li][variant].format(*v)
                    if q in seen:continue
                    expected=oracle(family,v)
                    quantities_found=quantities(q)
                    if [r["value"] for r in quantities_found]!=list(map(str,v)):
                        raise ValueError("Quantity extraction mismatch")
                    good=inspect(chosen,q);bad=inspect(rejected,q)
                    if good["status"]!="candidate" or good["answer"]!=str(expected) or not good["arithmetic_checked"]:
                        raise ValueError("Chosen plan failed independent numeric check")
                    if bad["status"]!="candidate" or bad["answer"]==str(expected):
                        continue
                    payload={"question":q,"quantities":quantities_found}
                    row={"split":split,"family":family,"language":lang,"question":q,"values":v,
                         "prompt":PROMPT+json.dumps(payload,ensure_ascii=False),
                         "chosen":chosen,"rejected":rejected,"expected":str(expected),
                         "rejected_answer":bad["answer"],"origin":"original_synthetic_template",
                         "semantic_review":"template_defined_not_independent"}
                    row["id"]=digest(row)
                    rows.append(row);seen.add(q);generated+=1
        result[split]=rows
    return result

def validate(splits):
    if set(splits)!={"train","validation","transfer"}:raise ValueError("Unexpected split")
    expected_counts={"train":192,"validation":48,"transfer":48}
    expected_source=generate()
    seen=set();ids=set()
    for split,rows in splits.items():
        if len(rows)!=expected_counts[split]:raise ValueError("Wrong split size")
        # Exact regeneration prevents relabeling or insertion of external answers.
        if rows!=expected_source[split]:raise ValueError("Corpus differs from pinned generator")
        for row in rows:
            if row["question"] in seen or row["id"] in ids:raise ValueError("Duplicate example")
            seen.add(row["question"]);ids.add(row["id"])
            if row["id"]!=digest({k:v for k,v in row.items() if k!="id"}):
                raise ValueError("Record checksum mismatch")
    return {"version":VERSION,"seed":SEED,"counts":expected_counts,
            "families":{k:dict(Counter(r["family"] for r in rows)) for k,rows in splits.items()},
            "languages":{k:dict(Counter(r["language"] for r in rows)) for k,rows in splits.items()},
            "corpus_sha256":digest(splits),"external_test_used_for_training":False,
            "all_targets_arithmetically_checked":True,"independent_semantic_review":False,
            "training_performed":False}

def export(directory):
    directory=Path(directory)
    directory.mkdir(parents=True,exist_ok=True)
    splits=generate();manifest=validate(splits)
    # Keep supervised targets and contrastive data separate from evaluation rows.
    files={}
    for split,rows in splits.items():
        name=split+".jsonl"
        if split=="train":
            data=[{"id":r["id"],"prompt":r["prompt"],"completion":r["chosen"],
                   "chosen":r["chosen"],"rejected":r["rejected"],"family":r["family"],
                   "language":r["language"]} for r in rows]
        else:
            data=rows
        raw=("".join(canonical(r)+"\n" for r in data)).encode()
        (directory/name).write_bytes(raw)
        files[name]=hashlib.sha256(raw).hexdigest()
    manifest["files_sha256"]=files
    (directory/"manifest.json").write_text(json.dumps(manifest,indent=2,ensure_ascii=False),encoding="utf-8")
    return manifest

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--output",type=Path,required=True)
    args=p.parse_args()
    print(json.dumps(export(args.output),indent=2,ensure_ascii=False))
    return 0

if __name__=="__main__":raise SystemExit(main())
