"""Paired synthetic robustness evaluation; not independent evidence."""
import json
import random
from fractions import Fraction
from collections import Counter
from .sapiens_curriculum import digest
from .sapiens_curriculum_v2 import generate as curriculum
from .sapiens_indexed import quantities, inspect, PROMPT
from .sapiens_training import score

SEED=2026121503
T={
 "sum_then_scale":{
 "en":("Each kit contains {a} blue and {b} red beads. Make {c} kits. Total beads?",
       "There are {d} unrelated boxes in storage. Assemble {c} kits, each with {a} blue and {b} red beads. Total beads in the kits?"),
 "fr":("Chaque kit contient {a} perles bleues et {b} rouges. Fabrique {c} kits. Total de perles ?",
       "Le dépôt contient {d} boîtes sans rapport avec les kits. Assemble {c} kits de {a} perles bleues et {b} rouges chacun. Total de perles des kits ?")},
 "net_share":{
 "en":("Remove {b} liters from {a} liters of water and share the rest among {c} equal containers. Liters per container?",
       "The warehouse also has {d} empty shelves. Divide the remainder equally among {c} containers after removing {b} liters from {a} liters of water. Liters per container?"),
 "fr":("Retire {b} litres de {a} litres d'eau puis partage le reste entre {c} récipients égaux. Litres par récipient ?",
       "Le dépôt possède aussi {d} étagères vides. Partage le reste entre {c} récipients égaux après avoir retiré {b} litres de {a} litres d'eau. Litres par récipient ?")},
 "product_plus_fixed":{
 "en":("Buy {a} bundles of {b} screws each and {c} loose screws. Total screws?",
       "The store has {d} chairs unrelated to the purchase. Buy {c} loose screws plus {a} bundles of {b} screws each. Total screws purchased?"),
 "fr":("Achète {a} lots de {b} vis chacun et {c} vis à l'unité. Total de vis ?",
       "Le magasin possède {d} chaises sans rapport avec l'achat. Achète {c} vis à l'unité et {a} lots de {b} vis chacun. Total de vis achetées ?")}}
EXPR={
 "sum_then_scale":("(N1+N2)*N3","N2*(N3+N4)"),
 "net_share":("(N2-N1)/N3","(N4-N3)/N2"),
 "product_plus_fixed":("N1*N2+N3","N3*N4+N2")}

def oracle(f,a,b,c):
    if f=="sum_then_scale":return (a+b)*c
    if f=="net_share":return Fraction(a-b,c)
    if f=="product_plus_fixed":return a*b+c
    raise ValueError("Unknown family")

def generate():
    rng=random.Random(SEED)
    existing={r["question"] for v in curriculum().values() for r in v}
    rows=[]
    for family in T:
        for lang in ("en","fr"):
            for i in range(4):
                a,b,c,d=rng.randint(180,199),rng.randint(160,179),rng.randint(160,199),rng.randint(200,229)
                group=f"{family}-{lang}-{i}"
                for variant,template,expr,c0 in (
                    ("base",0,EXPR[family][0],c),
                    ("reordered_distractor",1,EXPR[family][1],c),
                    ("counterfactual",1,EXPR[family][1],c+1)):
                    q=T[family][lang][template].format(a=a,b=b,c=c0,d=d)
                    expected=str(oracle(family,a,b,c0))
                    if q in existing:raise ValueError("Duplicate or overlapping question")
                    existing.add(q)
                    result=inspect(expr,q)
                    if result["status"]!="candidate" or not result["arithmetic_checked"] or result["answer"]!=expected:
                        raise ValueError("Reference expression does not match oracle")
                    row={"group":group,"variant":variant,"family":family,"language":lang,
                         "question":q,"chosen":expr,"expected":expected,
                         "prompt":PROMPT+json.dumps({"question":q,"quantities":quantities(q)},ensure_ascii=False)}
                    row["id"]=digest(row)
                    rows.append(row)
    return rows

def assess(report,rows):
    if not isinstance(report,dict) or type(report.get("total")) is not int or report["total"]!=len(rows):
        raise ValueError("Wrong evaluation size")
    records=report.get("records")
    if not isinstance(records,list) or len(records)!=len(rows):
        raise ValueError("Incomplete evaluation")
    results=[]
    for r,case in zip(records,rows):
        if not isinstance(r,dict) or r.get("id")!=case["id"]:
            raise ValueError("Unexpected record ID")
        output=r.get("output")
        completed=r.get("completed")
        if type(completed) is not bool or not isinstance(output,str) or len(output)>4096 or (not completed and output):
            raise ValueError("Invalid output")
        results.append({**{k:case[k] for k in ("id","group","variant","language","family")},
                        "completed":completed,"correct":completed and score(output,case)["correct"]})
    groups={}
    variants=Counter()
    languages=Counter()
    for r in results:
        groups.setdefault(r["group"],[]).append(r["correct"])
        if r["correct"]:
            variants[r["variant"]]+=1
            languages[r["language"]]+=1
    return {"records":results,"correct":sum(r["correct"] for r in results),
            "completed":sum(r["completed"] for r in results),
            "robust_groups":sum(len(g)==3 and all(g) for g in groups.values()),
            "variants":dict(variants),"languages":dict(languages)}

def compare(before,after):
    rows=generate()
    b,a=assess(before,rows),assess(after,rows)
    checks={"complete":b["completed"]==a["completed"]==72,
            "all_variants_at_least_75_percent":all(a["variants"].get(v,0)>=18 for v in ("base","reordered_distractor","counterfactual")),
            "both_languages_at_least_75_percent":all(a["languages"].get(l,0)>=27 for l in ("en","fr")),
            "robust_groups_at_least_75_percent":a["robust_groups"]>=18,
            "robust_group_gain":a["robust_groups"]>b["robust_groups"],
            "no_case_regression":all(not x["correct"] or y["correct"] for x,y in zip(b["records"],a["records"]))}
    return {"suite_sha256":digest(rows),"before":b,"after":a,"checks":checks,
            "synthetic_robustness_passed":all(checks.values()),
            "independent_validation":False,"automatic_promotion":False}
