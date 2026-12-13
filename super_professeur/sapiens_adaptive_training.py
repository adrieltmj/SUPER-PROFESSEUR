"""Continue the verified experimental adapter with new compositional data.

Old validation/transfer scores are development diagnostics, never fresh tests.
No external benchmark rows or old evaluation examples enter training.
"""
import argparse
import asyncio
import json
import hashlib
import random
from pathlib import Path
from fractions import Fraction
from collections import Counter
from .sapiens_curriculum import generate,validate,digest
from .sapiens_indexed import inspect,quantities,PROMPT
from .sapiens_training import MODEL,REVISION,CORPUS,RANK,ALPHA,attach,tensor_digest,train,evaluate,score

SEED=20261223
# Different expression structures from both original transfer targets.
PATTERNS=(
 ("N1*N2+N3",lambda a,b,c:a*b+c,
  ("A delivery contains {0} bags of {1} bolts each. Add {2} loose bolts. Find the total.",
   "Une livraison contient {0} sacs de {1} boulons chacun. On ajoute {2} boulons. Quel est le total ?",
   "A shop stocks {0} packs of {1} cards and buys {2} single cards. Count all cards.",
   "Un magasin reçoit {0} lots de {1} cartes et achète {2} cartes isolées. Combien en tout ?")),
 ("N1/N2-N3",lambda a,b,c:Fraction(a,b)-c,
  ("Share {0} liters among {1} tanks. Drain {2} liters from one tank. Find its remaining volume.",
   "On partage {0} litres entre {1} cuves. On retire {2} litres d'une cuve. Quel volume reste ?",
   "Divide {0} meters into {1} equal lengths. Cut {2} meters off one. Find its new length.",
   "On coupe {0} mètres en {1} morceaux égaux puis retire {2} mètres d'un morceau. Quelle longueur reste ?")),
 ("(N1+N2)*N3",lambda a,b,c:(a+b)*c,
  ("A club buys {0} red and {1} blue tickets. Each costs {2} dollars. Find the total price.",
   "Un club achète {0} billets rouges et {1} bleus à {2} dollars chacun. Quel est le prix total ?",
   "There are {0} small and {1} large parcels. Each has a shipping fee of {2} dollars. Find all fees.",
   "Il y a {0} petits et {1} grands colis. Chaque envoi coûte {2} dollars. Quel est le coût total ?")),
 ("N1*N2-N3*N4",lambda a,b,c,d:a*b-c*d,
  ("A warehouse stores {0} boxes of {1} jars. It sends away {2} boxes of {3} jars. Find the remaining jars.",
   "Un dépôt stocke {0} cartons de {1} pots. Il expédie {2} cartons de {3} pots. Combien de pots restent ?",
   "A factory produces {0} batches of {1} parts and discards {2} batches of {3} parts. Find the usable count.",
   "Une usine produit {0} lots de {1} pièces et rejette {2} lots de {3} pièces. Combien de pièces restent ?"))
)
COMPOSITION=(
 ("(N1*N2+N3)/N4",lambda a,b,c,d:Fraction(a*b+c,d),
  ("Combine {0} boxes of {1} beads each with {2} loose beads. Share among {3} people. How many per person?",
   "On réunit {0} boîtes de {1} perles et {2} perles isolées. On partage entre {3} personnes. Combien par personne ?")),
 ("N1*(N2+N3)",lambda a,b,c:a*(b+c),
  ("There are {0} kits, each containing {1} red and {2} blue beads. Count all beads.",
   "Il y a {0} kits contenant chacun {1} perles rouges et {2} bleues. Combien de perles en tout ?"))
)
ORDER_COMPOSITION=(
 ("N1*(N2-N3)",lambda a,b,c:a*(b-c),
  ("There are {0} boxes with {1} items each. Remove {2} items from every box. Count the remaining items.",
   "Il y a {0} boîtes de {1} objets chacune. On retire {2} objets de chaque boîte. Combien restent en tout ?")),
 ("N1/(N2+N3)",lambda a,b,c:Fraction(a,b+c),
  ("Share {0} liters equally among {1} adults and {2} children. Find each person's share.",
   "On répartit {0} litres également entre {1} adultes et {2} enfants. Quel volume reçoit chaque personne ?"))
)
# Contrast operation order, not merely token choice. Targets are training-only.
ORDER_NEGATIVES={
 "N1*N2+N3":"N1*(N2+N3)",
 "N1/N2-N3":"N1/N2+N3",
 "(N1+N2)*N3":"N1+N2*N3",
 "N1*N2-N3*N4":"N1*N2+N3*N4",
 "(N1*N2+N3)/N4":"N1*N2+N3/N4",
 "N1*(N2+N3)":"N1*N2+N3",
 "N1*(N2-N3)":"N1*N2-N3",
 "N1/(N2+N3)":"N1/N2+N3"
}
FRESH=(
 ("(N1-N2)*N3",lambda a,b,c:(a-b)*c,
  ("A shop has {0} packets, sells {1}, and each remaining packet contains {2} seeds. Count the seeds left.",
   "Un magasin possède {0} sachets, en vend {1} et chaque sachet restant contient {2} graines. Combien de graines restent ?")),
 ("(N1+N2)/N3",lambda a,b,c:Fraction(a+b,c),
  ("Combine {0} liters from one tank and {1} from another. Share equally among {2} vessels. Find each volume.",
   "On mélange {0} litres et {1} litres puis répartit également entre {2} récipients. Quel volume par récipient ?"))
)

def build_group(patterns,count,lo,hi,seed,split):
    rng=random.Random(seed);rows=[];seen=set()
    for expr,oracle,templates in patterns:
        n=max(int(x) for x in __import__("re").findall(r"N(\d+)",expr))
        for i,template in enumerate(templates):
            added=0
            for attempt in range(1000):
                if added==count:break
                v=[rng.randint(lo,hi) for _ in range(n)]
                # Construct a feasible initial volume rather than reject rare combinations.
                if expr=="N1/N2-N3":
                    v[0]=v[1]*(v[2]+rng.randint(1,20))
                target=oracle(*v)
                if target<=0:continue
                question=template.format(*v)
                if question in seen:continue
                found=quantities(question)
                if [r["value"] for r in found]!=list(map(str,v)):raise ValueError("Quantity mismatch")
                result=inspect(expr,question)
                if result["status"]!="candidate" or result["answer"]!=str(target) or not result["arithmetic_checked"]:
                    raise ValueError("New target mismatch")
                row={"split":split,"family":expr,"language":"en" if i%2==0 else "fr","question":question,
                     "values":v,"chosen":expr,"expected":str(target),
                     "prompt":PROMPT+json.dumps({"question":question,"quantities":found},ensure_ascii=False)}
                row["id"]=digest(row);rows.append(row);seen.add(question);added+=1
            if added!=count:raise RuntimeError("Sampling exhausted")
    return rows

def corpus():
    old=generate()
    if validate(old)["corpus_sha256"]!=CORPUS:raise ValueError("Original corpus changed")
    extra=build_group(PATTERNS,8,3,30,SEED,"train")
    fresh=build_group(FRESH,12,61,90,SEED+1,"fresh_transfer")
    training=old["train"]+extra
    all_rows=training+old["validation"]+old["transfer"]+fresh
    if len({r["question"] for r in all_rows})!=len(all_rows):raise ValueError("Question leakage")
    if {r["chosen"] for r in training}&{r["chosen"] for r in fresh}:raise ValueError("Structure leakage")
    return training,{"validation":old["validation"],"transfer":old["transfer"],"fresh_transfer":fresh}

def restore(cpu,directory):
    from safetensors import safe_open
    path=directory/"experimental_adapter.safetensors"
    report=json.loads((directory/"report.json").read_text(encoding="utf-8"))
    if report["model"]!=MODEL or report["revision"]!=REVISION or report["corpus_sha256"]!=CORPUS:
        raise ValueError("Wrong historical model")
    adapters=attach(cpu.model,cpu.torch)
    frozen={n:p for n,p in cpu.model.named_parameters() if not p.requires_grad}
    with safe_open(str(path),framework="pt",device="cpu") as f:
        if f.metadata()!={"model":MODEL,"revision":REVISION,"rank":str(RANK),"alpha":str(ALPHA)} or set(f.keys())!=set(adapters):
            raise ValueError("Invalid adapter schema")
        with cpu.torch.no_grad():
            for name,p in adapters.items():
                t=f.get_tensor(name)
                if t.shape!=p.shape or t.dtype!=p.dtype or not cpu.torch.isfinite(t).all():raise ValueError("Invalid tensor")
                p.copy_(t)
    if tensor_digest(adapters)!=report["training"]["adapter_after_sha256"] or tensor_digest(frozen)!=report["training"]["base_after_sha256"]:
        raise ValueError("Historical parameter digest mismatch")
    return adapters,report

def verify_historical(report,sets):
    for name in ("validation","transfer"):
        old=report["after"][name];rows=sets[name]
        if [r["id"] for r in old["records"]]!=[r["id"] for r in rows]:raise ValueError("Historical split mismatch")
        actual=[score(rec["output"],row) for rec,row in zip(old["records"],rows)]
        if any(rec["correct"] is not s["correct"] for rec,s in zip(old["records"],actual)):
            raise ValueError("Historical score mismatch")
        if old["correct"]!=sum(s["correct"] for s in actual):raise ValueError("Historical aggregate mismatch")
    if report["after"]["validation"]["correct"]!=29 or report["after"]["transfer"]["correct"]!=12:
        raise ValueError("Unexpected historical baseline")

def quality(before,after,historical):
    checks={}
    for name in ("validation","transfer","fresh_transfer"):
        b,a=before[name],after[name]
        checks[name+"_complete"]=b["total"]==a["total"]==b["completed"]==a["completed"]==48
        checks[name+"_same_cases"]=[r["id"] for r in b["records"]]==[r["id"] for r in a["records"]]
        checks[name+"_no_regression"]=all(not x["correct"] or y["correct"] for x,y in zip(b["records"],a["records"]))
        checks[name+"_gain"]=a["correct"]>b["correct"]
        checks[name+"_threshold"]=a["correct"]>=36
    for name in ("validation","transfer"):
        old=historical["after"][name]["records"]
        checks[name+"_historical_no_regression"]=[r["id"] for r in old]==[r["id"] for r in after[name]["records"]] and all(not x["correct"] or y["correct"] for x,y in zip(old,after[name]["records"]))
    return {"checks":checks,"pilot_quality_passed":all(checks.values()),
            "automatic_promotion":False,"external_quality_gate_passed":False}

def balanced_replay(rows,budget=160):
    """Deterministic round robin by family and language, no held-out rows."""
    groups={}
    for row in rows:
        if row["split"]!="train":raise ValueError("Replay requires training rows")
        groups.setdefault((row["family"],row["language"]),[]).append(row)
    if not groups or not 0<budget<=len(rows):raise ValueError("Invalid replay budget")
    # Keep language pairs together when distributing the remainder.
    keys=sorted(groups)
    output=[]
    for i in range(max(map(len,groups.values()))):
        for key in keys:
            if i<len(groups[key]):output.append(groups[key][i])
            if len(output)==budget:return output
    raise ValueError("Replay sampling exhausted")

def order_contrast(row):
    if row["split"]!="train":raise ValueError("Contrast requires training rows")
    alternative=ORDER_NEGATIVES.get(row["chosen"])
    if not alternative:return row
    wrong=inspect(alternative,row["question"])
    if wrong["status"]!="candidate" or wrong["answer"]==row["expected"]:
        return row
    result={k:v for k,v in row.items() if k!="id"}
    result["rejected"]=alternative
    result["rejected_answer"]=wrong["answer"]
    result["id"]=digest(result)
    return result

def effective_training(rows,sets):
    replay=balanced_replay(generate()["train"],128)
    composition=build_group(COMPOSITION,8,3,30,SEED+2,"train")
    composition+=build_group(ORDER_COMPOSITION,8,3,30,SEED+3,"train")
    effective=[order_contrast(r) for r in rows+composition]+replay
    heldout=[row for group in sets.values() for row in group]
    if {r["chosen"] for r in composition}&{r["chosen"] for r in heldout}:
        raise ValueError("Composition structure leakage")
    if len(effective)>512 or {r["id"] for r in effective}&{r["id"] for r in heldout} or {r["question"] for r in effective}&{r["question"] for r in heldout}:
        raise ValueError("Replay budget or evaluation leakage")
    return effective,replay,composition

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--historical",type=Path,required=True)
    p.add_argument("--output",type=Path,required=True)
    p.add_argument("--allow-download",action="store_true")
    args=p.parse_args()
    if not args.allow_download:p.error("Explicit model download permission required")
    from .sapiens_cpu import CPUModel
    from safetensors.torch import save_file
    rows,sets=corpus()
    cpu=CPUModel(MODEL,REVISION,True)
    adapters,historical=restore(cpu,args.historical)
    verify_historical(historical,sets)
    before={k:asyncio.run(evaluate(cpu,v)) for k,v in sets.items()}
    replay_rows,replay,composition=effective_training(rows,sets)
    adapters,training=train(cpu,replay_rows,epochs=1,lr=0.0001,initial=adapters,contrastive=True)
    training["replay_examples"]=len(replay)
    training["replay_distribution"]={f"{f}:{l}":n for (f,l),n in Counter((r["family"],r["language"]) for r in replay).items()}
    training["composition_examples"]=len(composition)
    training["order_contrast_examples"]=sum(r["chosen"] in ORDER_NEGATIVES and "rejected" in r for r in replay_rows)
    training["effective_corpus_sha256"]=digest(replay_rows)
    after={k:asyncio.run(evaluate(cpu,v)) for k,v in sets.items()}
    result=quality(before,after,historical)
    args.output.mkdir(parents=True,exist_ok=True)
    # Failed candidates remain diagnostic artifacts, never deployable checkpoints.
    checkpoint_name="experimental_adapter.safetensors" if result["pilot_quality_passed"] else "rejected_adapter.safetensors"
    save_file({n:p.detach().cpu().contiguous() for n,p in adapters.items()},
              str(args.output/checkpoint_name),
              metadata={"model":MODEL,"revision":REVISION,"rank":str(RANK),"alpha":str(ALPHA)})
    report={"model":MODEL,"revision":REVISION,"corpus_sha256":digest(rows),
            "original_corpus_sha256":CORPUS,"training":training,"before":before,"after":after,"quality":result,
            "fresh_transfer_sha256":digest(sets["fresh_transfer"]),"historical_report_sha256":hashlib.sha256((args.historical/"report.json").read_bytes()).hexdigest(),
            "training_performed":True,"external_test_used_for_training":False,
            "checkpoint_file":checkpoint_name,"checkpoint_eligible":result["pilot_quality_passed"]}
    (args.output/"report.json").write_text(json.dumps(report,indent=2),encoding="utf-8")
    print(json.dumps({"training":{k:v for k,v in training.items() if k!="losses"},
                      "before":{k:{n:v for n,v in r.items() if n!="records"} for k,r in before.items()},
                      "after":{k:{n:v for n,v in r.items() if n!="records"} for k,r in after.items()},
                      "quality":result},indent=2))
    return 0 if result["pilot_quality_passed"] else 1

if __name__=="__main__":raise SystemExit(main())
