"""Replay anchors and fresh legacy-skill checks for the synthetic V2 pilot."""
import json
import random
from collections import defaultdict, Counter
from .sapiens_curriculum import generate as old, digest, oracle, FAMILIES, TRAIN_FAMILIES
from .sapiens_curriculum_v2 import generate as v2
from .sapiens_indexed import inspect, quantities, PROMPT
from .sapiens_training import score

SEED=2026121505
TEMPLATES={
 "sum":("A museum displays {0} paintings downstairs and {1} upstairs. Total paintings?",
        "Un musée expose {0} tableaux en bas et {1} en haut. Total de tableaux ?"),
 "difference":("A library owns {0} maps and lends {1}. How many remain in the library?",
               "Une bibliothèque possède {0} cartes et en prête {1}. Combien restent sur place ?"),
 "product":("A warehouse stacks {0} pallets with {1} tiles on each. Total tiles?",
            "Un dépôt empile {0} palettes de {1} carreaux chacune. Total de carreaux ?"),
 "share":("Pour {0} liters equally into {1} identical barrels. Volume per barrel?",
          "Verse {0} litres également dans {1} tonneaux identiques. Volume par tonneau ?"),
 "inventory":("A farmer packs {0} baskets of {1} peaches each, then removes {2} peaches. Remaining peaches?",
              "Un agriculteur prépare {0} paniers de {1} pêches chacun puis retire {2} pêches. Combien en reste-t-il ?"),
 "discount":("A desk costs {0} dollars. Apply a {1}% price reduction. Final price?",
             "Un bureau coûte {0} dollars. Applique une réduction de {1}%. Prix final ?")
}

def anchors():
    """Fixed shared rehearsal examples drawn only from original training."""
    buckets=defaultdict(list)
    for r in old()["train"]:
        buckets[(r["family"],r["language"])].append(r)
    rng=random.Random(SEED)
    rows=[]
    for k in sorted(buckets):
        rows.extend(rng.sample(buckets[k],4))
    if len(rows)!=48 or len({r["id"] for r in rows})!=48:raise RuntimeError("Invalid anchors")
    return rows

def generate():
    """72 fresh legacy arithmetic questions, never inserted into training."""
    rng=random.Random(SEED+1)
    seen={r["question"] for group in v2().values() for r in group}
    seen.update(r["question"] for group in old().values() for r in group)
    rows=[]
    for family in TRAIN_FAMILIES:
        n,expr,_=FAMILIES[family]
        for li,lang in enumerate(("en","fr")):
            for i in range(6):
                values=[rng.randint(240,399) for _ in range(n)]
                if family=="difference":
                    values[0],values[1]=max(values)+1,min(values)
                if family=="discount":
                    values[1]=rng.randint(36,39)
                q=TEMPLATES[family][li].format(*values)
                if q in seen:raise ValueError("Duplicate retention question")
                seen.add(q)
                found=quantities(q)
                expected=str(oracle(family,values))
                result=inspect(expr,q)
                if [r["value"] for r in found]!=list(map(str,values)) or result["status"]!="candidate" or result["answer"]!=expected or not result["arithmetic_checked"]:
                    raise ValueError("Retention reference mismatch")
                row={"family":family,"language":lang,"question":q,"chosen":expr,"expected":expected,
                     "prompt":PROMPT+json.dumps({"question":q,"quantities":found},ensure_ascii=False)}
                row["id"]=digest(row)
                rows.append(row)
    return rows

def assess(report,rows):
    if not isinstance(report,dict) or type(report.get("total")) is not int or report["total"]!=len(rows):
        raise ValueError("Invalid retention report")
    records=report.get("records")
    if not isinstance(records,list) or len(records)!=len(rows):raise ValueError("Missing retention observations")
    grades=[]
    for obs,row in zip(records,rows):
        if not isinstance(obs,dict) or obs.get("id")!=row["id"]:raise ValueError("Wrong retention case")
        done,text=obs.get("completed"),obs.get("output")
        if type(done) is not bool or not isinstance(text,str) or len(text)>4096 or (not done and text):
            raise ValueError("Invalid retention observation")
        grades.append({"id":row["id"],"family":row["family"],"language":row["language"],
                       "completed":done,"correct":done and score(text,row)["correct"]})
    return grades

def compare(reference,candidate,rows=None):
    canonical=generate()
    if rows is not None and rows!=canonical:raise ValueError("Noncanonical retention suite")
    rows=canonical
    a,b=assess(reference,rows),assess(candidate,rows)
    losses=[x["id"] for x,y in zip(a,b) if x["correct"] and not y["correct"]]
    gains=[x["id"] for x,y in zip(a,b) if not x["correct"] and y["correct"]]
    counts=Counter((r["family"],r["language"]) for r in b if r["correct"])
    family_scores={f:sum(counts[(f,l)] for l in ("en","fr")) for f in TRAIN_FAMILIES}
    language_scores={l:sum(counts[(f,l)] for f in TRAIN_FAMILIES) for l in ("en","fr")}
    checks={"complete":all(r["completed"] for r in a+b),
            "zero_previous_correct_losses":not losses,
            "each_family_at_least_75_percent":all(n>=9 for n in family_scores.values()),
            "each_language_at_least_75_percent":all(n>=27 for n in language_scores.values())}
    return {"suite_sha256":digest(rows),"total":len(rows),
            "before_correct":sum(r["correct"] for r in a),"after_correct":sum(r["correct"] for r in b),
            "lost_ids":losses,"gained_ids":gains,"family_scores":family_scores,"language_scores":language_scores,
            "checks":checks,"retention_passed":all(checks.values()),
            "scope":"synthetic legacy arithmetic only","independent_validation":False}
