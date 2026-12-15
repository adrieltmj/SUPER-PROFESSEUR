"""Fresh V3 context groups and a paired, fail-closed experimental evaluation."""
import json
import random
import re
from collections import defaultdict,Counter
from fractions import Fraction
from .sapiens_curriculum import digest,generate as v1
from .sapiens_curriculum_v2 import generate as v2
from .sapiens_curriculum_v3 import generate as v3
from .sapiens_checkpoint_selection import partition
from .sapiens_generalization import generate as robustness,assess as assess_robustness
from .sapiens_retention import generate as retention,compare as compare_retention
from .sapiens_multidisciplinary import generate as direct_suite,observe
from .sapiens_multidisciplinary_training import direct_rows
from .sapiens_independent import grade as grade_direct,validate_hash
from .sapiens_indexed import quantities,inspect,PROMPT
from .sapiens_training import MODEL,REVISION,evaluate,score,tensor_digest

SEED=2026121510
SCENARIOS={
 "journey":(("a","b","c","d"),("a/b","b+d","(a+c)/(b+d)"),
 ("A vehicle covers {a} meters in {b} seconds, then {c} meters in {d} seconds.",
  "Un véhicule parcourt {a} mètres en {b} secondes, puis {c} mètres en {d} secondes."),
 (("Average speed during the first leg in m/s?","Total elapsed seconds?","Overall average speed in m/s?"),
  ("Vitesse moyenne du premier trajet en m/s ?","Durée totale en secondes ?","Vitesse moyenne globale en m/s ?"))),
 "meter":(("a","b","c","d"),("a-b","c-d","(a-b)/(c-d)"),
 ("At hour {d}, a water meter reads {b} liters; at hour {c}, it reads {a} liters.",
  "À l'heure {d}, un compteur d'eau indique {b} litres ; à l'heure {c}, il indique {a} litres."),
 (("Liters consumed?","Elapsed hours?","Average consumption in liters per hour?"),
  ("Litres consommés ?","Heures écoulées ?","Consommation moyenne en litres par heure ?"))),
 "unit_price":(("a","b","c"),("b/a","c*b/a","(a+c)*b/a"),
 ("A supplier charges {b} dollars for {a} identical units. Another order requests {c} units at the same unit price.",
  "Un fournisseur facture {b} dollars pour {a} unités identiques. Une autre commande porte sur {c} unités au même prix unitaire."),
 (("Price per unit?","Price of the other order?","Combined price of both orders?"),
  ("Prix par unité ?","Prix de l'autre commande ?","Prix combiné des deux commandes ?"))),
 "net_flow":(("a","b","c","d"),("a-b","(a-b)*c","d+(a-b)*c"),
 ("A tank initially holds {d} liters. Inflow is {a} liters per minute and outflow is {b} liters per minute, both constant for {c} minutes. Assume sufficient capacity.",
  "Une cuve contient initialement {d} litres. Le débit entrant est de {a} litres par minute et le débit sortant de {b} litres par minute, constants pendant {c} minutes. Suppose une capacité suffisante."),
 (("Net inflow per minute?","Volume gained?","Final volume in the tank?"),
  ("Débit net entrant par minute ?","Volume gagné ?","Volume final dans la cuve ?")))
}

def oracle(name,values):
    a,b,c,*rest=map(Fraction,values)
    if name=="unit_price":return b/a,c*(b/a),b+c*(b/a)
    d=rest[0]
    if name=="journey":return a/b,b+d,(a+c)/(b+d)
    if name=="meter":return a-b,c-d,(a-b)/(c-d)
    if name=="net_flow":return a-b,a*c-b*c,d+a*c-b*c
    raise ValueError("Unknown scenario")

def fresh():
    seen={r["question"] for source in (v1(),v2(),v3()) for rows in source.values() for r in rows}
    seen.update(r["question"] for rows in (robustness(),retention(),direct_rows()) for r in rows)
    rng=random.Random(SEED);rows=[]
    for name,(roles,expressions,templates,questions) in SCENARIOS.items():
        used=set()
        for li,lang in enumerate(("en","fr")):
            template=templates[li]
            order=re.findall(r"\{([abcd])\}",template)
            refs={role:"N"+str(i+1) for i,role in enumerate(order)}
            for _ in range(2):
                for attempt in range(1000):
                    values=tuple(rng.sample(range(500,700),len(roles)))
                    if name in ("meter","net_flow") and values[0]<=values[1]:continue
                    if name=="meter" and values[2]<=values[3]:continue
                    targets=oracle(name,values)
                    if len(set(targets))==3 and all(x>0 for x in targets) and values not in used:break
                else:raise RuntimeError("Sampling exhausted")
                used.add(values)
                context=template.format(**dict(zip(roles,values)))
                group=digest(["fresh-v3",name,lang,context])
                for i,question in enumerate(questions[li]):
                    q=context+" "+question
                    if q in seen:raise ValueError("Duplicate fresh question")
                    seen.add(q)
                    found=quantities(q)
                    if [r["value"] for r in found]!=[str(values[roles.index(role)]) for role in order]:
                        raise ValueError("Quantity mapping mismatch")
                    expression=re.sub(r"[abcd]",lambda m:refs[m[0]],expressions[i])
                    checked=inspect(expression,q)
                    if checked["status"]!="candidate" or checked["answer"]!=str(targets[i]):raise ValueError("Reference mismatch")
                    row={"group":group,"family":name,"language":lang,"task":i,"question":q,"chosen":expression,"expected":str(targets[i]),
                         "prompt":PROMPT+json.dumps({"question":q,"quantities":found},ensure_ascii=False)}
                    row["id"]=digest(row);rows.append(row)
    if len(rows)!=48:raise ValueError("Wrong fresh suite size")
    return rows

def suites():
    split=partition()
    return {"validation":split["final_validation"],"transfer":split["transfer"],
            "fresh":fresh(),"robustness":robustness(),"retention":retention()}

def commitment():
    p,k=direct_suite()
    return digest({"indexed":suites(),"direct_prompts":p,"direct_key_sha256":digest(k)})

def identity(adapter_sha256):
    validate_hash(adapter_sha256)
    return MODEL+"@"+REVISION+"#adapter:"+adapter_sha256

async def collect_state(cpu,adapters):
    before=tensor_digest(adapters)
    if cpu.name!=MODEL or cpu.revision!=REVISION:raise ValueError("Unexpected base")
    reports={}
    for name,rows in suites().items():reports[name]=await evaluate(cpu,rows)
    reports["direct"]=await observe(cpu,adapters)
    if tensor_digest(adapters)!=before:raise RuntimeError("Evaluation changed adapter")
    return {"identity":identity(before),"suite_sha256":commitment(),"reports":reports}

def grouped(rows,report):
    records=report.get("records")
    if type(report.get("total")) is not int or report["total"]!=len(rows) or not isinstance(records,list) or len(records)!=len(rows):raise ValueError("Wrong evaluation size")
    result=[];groups=defaultdict(list);langs=Counter();families=Counter()
    for case,obs in zip(rows,records):
        if obs.get("id")!=case["id"] or type(obs.get("completed")) is not bool or not isinstance(obs.get("output"),str) or len(obs["output"])>4096 or (not obs["completed"] and obs["output"]):
            raise ValueError("Invalid observation")
        correct=obs["completed"] and score(obs["output"],case)["correct"]
        result.append({"id":case["id"],"correct":correct,"completed":obs["completed"]})
        groups[case["group"]].append(correct)
        langs[case["language"]]+=int(correct);families[case["family"]]+=int(correct)
    if any(len(g)!=3 for g in groups.values()):raise ValueError("Incomplete context group")
    return {"records":result,"correct":sum(r["correct"] for r in result),"total":len(rows),
            "completed":sum(r["completed"] for r in result),"groups_correct":sum(all(g) for g in groups.values()),"groups_total":len(groups),
            "languages":dict(langs),"families":dict(families)}

def regrade(state,expected_sha256):
    p,k=direct_suite()
    expected=identity(expected_sha256)
    if state.get("identity")!=expected or state.get("suite_sha256")!=commitment():raise ValueError("Evaluation commitment mismatch")
    rows=suites();r=state["reports"]
    if set(r)!=set(rows)|{"direct"}:raise ValueError("Incomplete suites")
    out={name:grouped(rows[name],r[name]) for name in ("validation","transfer","fresh")}
    out["robustness"]=assess_robustness(r["robustness"],rows["robustness"])
    out["retention"]=compare_retention(r["retention"],r["retention"],rows["retention"])
    out["direct"]=grade_direct(p,k,r["direct"],expected,digest(k))
    return out

def compare(states,hashes):
    names=("baseline_v2","v3_arithmetic","v3_final")
    if set(states)!=set(names) or set(hashes)!=set(names) or len(set(hashes.values()))!=3:raise ValueError("Three distinct states required")
    b,a,f=(regrade(states[n],hashes[n]) for n in names)
    checks={}
    for name in ("validation","transfer","fresh"):
        x,y,z=b[name],a[name],f[name]
        checks[name+"_complete"]=all(t["completed"]==48 for t in (x,y,z))
        checks[name+"_accuracy"]=z["correct"]>=36 and all(z["languages"].get(l,0)>=18 for l in ("en","fr"))
        checks[name+"_groups"]=z["groups_correct"]>=12
        checks[name+"_no_loss"]=all(not r["correct"] or q["correct"] for t in (x,y) for r,q in zip(t["records"],z["records"]))
        if name in ("transfer","fresh"):checks[name+"_gain_over_v2"]=z["correct"]>x["correct"]
    r=f["robustness"]
    checks["robustness_complete"]=all(t["robustness"]["completed"]==72 for t in (b,a,f))
    checks["robustness_threshold"]=r["robust_groups"]>=18 and all(r["variants"].get(v,0)>=18 for v in ("base","reordered_distractor","counterfactual")) and all(r["languages"].get(l,0)>=27 for l in ("en","fr"))
    checks["robustness_no_loss"]=all(not x["correct"] or y["correct"] for t in (b,a) for x,y in zip(t["robustness"]["records"],r["records"]))
    retention_rows=suites()["retention"]
    for name in names[:2]:
        checks["retention_"+name]=compare_retention(states[name]["reports"]["retention"],states["v3_final"]["reports"]["retention"],retention_rows)["retention_passed"]
    checks["direct_complete"]=all(t["direct"]["checks"]["all_calls_complete"] for t in (b,a,f))
    checks["direct_threshold"]=f["direct"]["objective_thresholds_met"]
    checks["direct_no_loss"]=all(not x["correct"] or y["correct"] for t in (b,a) for x,y in zip(t["direct"]["records"],f["direct"]["records"]))
    return {"checks":checks,"scores":dict(zip(names,(b,a,f))),"pilot_thresholds_met":all(checks.values()),
            "suite_sha256":commitment(),"model_hashes":hashes,"inference_authenticated":False,
            "independent_validation":False,"educational_effectiveness_verified":False,"automatic_promotion":False,"release_ready":False}
