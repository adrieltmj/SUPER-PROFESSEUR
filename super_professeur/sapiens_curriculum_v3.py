"""V3 contrastive question groups: same context, different mathematical goals."""
import argparse
import json
import random
import re
from collections import Counter
from fractions import Fraction
from pathlib import Path
from .sapiens_curriculum import digest,canonical,generate as v1
from .sapiens_curriculum_v2 import generate as v2
from .sapiens_generalization import generate as robustness
from .sapiens_retention import generate as retention
from .sapiens_indexed import quantities,inspect,PROMPT

VERSION="indexed-contrastive-v3"
SEED=2026121507
# Each context: roles, three expressions, independent arithmetic oracle,
# and bilingual scenarios with permuted mention order.
SCENARIOS={
 "stock":(
 ("a","b","c"),("a+b","a+b-c","a-b"),
 (("en","A storeroom receives {a} lamps on Monday and {b} on Tuesday. It ships {c} lamps."),
  ("en","A shipment of {c} lamps leaves a stockroom after receipts of {b} on Tuesday and {a} on Monday."),
  ("en","After dispatching {c} lamps, an inventory clerk records receipts of {a} on Monday and {b} on Tuesday."),
  ("fr","Un dépôt reçoit {a} lampes lundi et {b} mardi. Il expédie {c} lampes."),
  ("fr","Une livraison de {c} lampes quitte le dépôt après des réceptions de {b} mardi et {a} lundi."),
  ("fr","Après avoir expédié {c} lampes, le magasinier note les réceptions de {a} lundi et {b} mardi.")),
 (("Total received?","Net stock increase?","How many more arrived Monday than Tuesday?"),
  ("Total reçu ?","Augmentation nette du stock ?","Combien de lampes de plus sont arrivées lundi que mardi ?"))),
 "boxes":(
 ("a","b","c"),("a*b","a*b+c","a*b-c"),
 (("en","A workshop has {a} crates with {b} screws in each, plus {c} loose screws."),
  ("en","Beside {c} loose screws stand {a} crates, each containing {b} screws."),
  ("en","Each of the crates holds {b} screws. There are {a} crates and {c} unboxed screws."),
  ("fr","Un atelier a {a} caisses de {b} vis chacune et {c} vis en vrac."),
  ("fr","À côté de {c} vis en vrac se trouvent {a} caisses de {b} vis chacune."),
  ("fr","Chaque caisse contient {b} vis. Il y a {a} caisses et {c} vis non emballées.")),
 (("How many boxed screws?","How many screws in all?","How many more boxed than loose screws?"),
  ("Combien de vis en caisse ?","Combien de vis au total ?","Combien de vis en caisse de plus qu'en vrac ?"))),
 "share_extra":(
 ("a","b","c"),("a/b","a/b+c","a+c"),
 (("en","Share {a} liters equally among {b} tanks, then add {c} liters to just one tank."),
  ("en","An extra {c} liters goes into one of {b} tanks after {a} liters was shared equally among them."),
  ("en","There are {b} tanks. Divide {a} liters equally, then pour {c} additional liters into one tank."),
  ("fr","Partage {a} litres entre {b} cuves égales puis ajoute {c} litres à une seule cuve."),
  ("fr","Un supplément de {c} litres va dans une des {b} cuves après le partage égal de {a} litres."),
  ("fr","Il y a {b} cuves. Partage {a} litres également puis verse {c} litres de plus dans une cuve.")),
 (("Volume per tank before the addition?","Volume in the supplemented tank?","Total volume in all tanks after addition?"),
  ("Volume par cuve avant l'ajout ?","Volume dans la cuve complétée ?","Volume total dans les cuves après l'ajout ?"))),
 "batches":(
 ("a","b","c","d"),("a*b","a*b+c*d","a*b-c*d"),
 (("en","Line A makes {a} batches of {b} parts. Line B makes {c} batches of {d} parts."),
  ("en","Line B makes {c} batches of {d} parts, while line A makes {a} batches of {b} parts."),
  ("en","Each A batch contains {b} parts, with {a} batches made. Each B batch contains {d} parts, with {c} batches made."),
  ("fr","La ligne A produit {a} lots de {b} pièces. La ligne B produit {c} lots de {d} pièces."),
  ("fr","La ligne B produit {c} lots de {d} pièces et la ligne A produit {a} lots de {b} pièces."),
  ("fr","Chaque lot A contient {b} pièces, avec {a} lots produits. Chaque lot B contient {d} pièces, avec {c} lots produits.")),
 (("Output of line A?","Combined output?","How many more parts does line A make than line B?"),
  ("Production de la ligne A ?","Production combinée ?","Combien de pièces de plus produit la ligne A que la ligne B ?"))),
 "pooled_share":(
 ("a","b","c","d"),("a+b","c+d","(a+b)/(c+d)"),
 (("en","Pool {a} liters from a well and {b} from a spring for {c} large and {d} small vessels; each gets the same volume."),
  ("fr","Réunis {a} litres d'un puits et {b} d'une source pour {c} grands et {d} petits récipients, tous également remplis.")),
 (("Total available water?","Total vessels?","Volume per vessel?"),
  ("Volume total disponible ?","Nombre total de récipients ?","Volume par récipient ?"))),
 "net_distribution":(
 ("a","b","c","d"),("a*b","a*b-c","(a*b-c)/d"),
 (("en","A plant fills {a} drums with {b} liters each, removes {c} liters total, and shares the remainder equally among {d} vessels."),
  ("fr","Une usine remplit {a} fûts de {b} litres chacun, retire {c} litres au total et partage le reste entre {d} récipients égaux.")),
 (("Volume before removal?","Volume remaining?","Volume per final vessel?"),
  ("Volume avant retrait ?","Volume restant ?","Volume par récipient final ?")))
}

def oracle(name,values):
    a,b,c,*rest=map(Fraction,values)
    if name=="stock":return (a+b,a+b-c,a-b)
    if name=="boxes":return (a*b,a*b+c,a*b-c)
    if name=="share_extra":return (a/b,a/b+c,a+c)
    d=rest[0]
    if name=="batches":return (a*b,a*b+c*d,a*b-c*d)
    if name=="pooled_share":return (a+b,c+d,(a+b)/(c+d))
    if name=="net_distribution":return (a*b,a*b-c,(a*b-c)/d)
    raise ValueError("Unknown scenario")

def generate():
    previous=v2()
    out={"train":list(previous["train"]),"validation":[],"transfer":[]}
    forbidden={r["question"] for source in (v1(),previous) for rows in source.values() for r in rows}
    forbidden.update(r["question"] for rows in (robustness(),retention()) for r in rows)
    seen=set(forbidden)
    rng=random.Random(SEED)
    names=tuple(SCENARIOS)
    for split,selected,count in (("train",names[:4],8),("validation",names[:4],4),("transfer",names[4:],4)):
        for name in selected:
            roles,formulas,templates,questions=SCENARIOS[name]
            used=set()
            for li,lang in enumerate(("en","fr")):
                for i in range(count):
                    variant=i%2 if split=="train" else 2
                    template=templates[li*3+variant][1] if split!="transfer" else templates[li][1]
                    for _ in range(1000):
                        values=tuple(rng.sample(range(20,80),len(roles)))
                        if name=="stock" and values[0]<=values[1]:continue
                        targets=oracle(name,values)
                        if any(x<=0 for x in targets) or len(set(targets))!=3 or values in used:continue
                        break
                    else:raise RuntimeError("Sampling exhausted")
                    used.add(values)
                    context=template.format(**dict(zip(roles,values)))
                    order=re.findall(r"\{([abcd])\}",template)
                    mapping={role:"N"+str(j+1) for j,role in enumerate(order)}
                    group=digest([VERSION,name,lang,context])
                    for task,query in enumerate(questions[li]):
                        question=context+" "+query
                        if question in seen:raise ValueError("Duplicate question")
                        found=quantities(question)
                        if [r["value"] for r in found]!=[str(values[roles.index(role)]) for role in order]:
                            raise ValueError("Quantity order mismatch")
                        chosen=re.sub(r"[abcd]",lambda m:mapping[m[0]],formulas[task])
                        rejected=re.sub(r"[abcd]",lambda m:mapping[m[0]],formulas[(task+1)%3])
                        good,bad=inspect(chosen,question),inspect(rejected,question)
                        if good["status"]!="candidate" or good["answer"]!=str(targets[task]) or bad["answer"]==good["answer"]:
                            raise ValueError("Reference mismatch")
                        row={"split":split,"family":name,"language":lang,"question":question,"prompt":PROMPT+json.dumps({"question":question,"quantities":found},ensure_ascii=False),
                             "chosen":chosen,"rejected":rejected,"expected":str(targets[task]),"rejected_answer":bad["answer"],"group":group,"task":task,"origin":VERSION,
                             "semantic_review":"template_defined_not_independent"}
                        row["id"]=digest(row)
                        out[split].append(row);seen.add(question)
    return out

def validate(splits):
    if splits!=generate():raise ValueError("Noncanonical corpus")
    counts={k:len(v) for k,v in splits.items()}
    if counts!={"train":576,"validation":96,"transfer":48}:raise ValueError("Unexpected counts")
    ids=set();groups={}
    for split,rows in splits.items():
        for r in rows:
            if r["id"] in ids or r["split"]!=split:raise ValueError("Invalid split")
            ids.add(r["id"])
            if r.get("origin")==VERSION:
                g=groups.setdefault(r["group"],(split,[]))
                if g[0]!=split:raise ValueError("Group crosses splits")
                g[1].append(r)
    if any({r["task"] for r in rows}!={0,1,2} or len(rows)!=3 or len({r["expected"] for r in rows})!=3 for _,rows in groups.values()):
        raise ValueError("Incomplete contrastive group")
    return {"version":VERSION,"seed":SEED,"counts":counts,"groups":dict(Counter(s for s,_ in groups.values())),
            "corpus_sha256":digest(splits),"old_evaluation_examples_used":0,
            "independent_semantic_review":False,"training_performed":False}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--output",type=Path,required=True)
    a=p.parse_args()
    splits=generate();manifest=validate(splits)
    a.output.mkdir(parents=True,exist_ok=False)
    for name,rows in splits.items():
        (a.output/(name+".jsonl")).write_text("".join(canonical(r)+"\n" for r in rows),encoding="utf-8")
    (a.output/"manifest.json").write_text(json.dumps(manifest,indent=2),encoding="utf-8")
    print(json.dumps(manifest,indent=2))
    return 0
if __name__=="__main__":raise SystemExit(main())
