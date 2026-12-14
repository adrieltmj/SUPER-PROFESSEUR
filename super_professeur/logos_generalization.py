"""LOGOS independent-format generalization diagnostic.

New deterministic mathematical combinations, separate from training. Never use
these cases for lesson selection, training or hyperparameter tuning. This is a
small internal holdout, not an externally administered benchmark.
"""
import argparse
import asyncio
import hashlib
import json
from fractions import Fraction
from pathlib import Path
from .contracts import ModelRequest
from .logos_intensive import normalize
from .logos_adaptive import _answer
from .logos_retention import restore
from .sapiens_training import MODEL, REVISION

TOPICS=("linear_equation","mean","fraction_addition","kinetic_energy")
LANGUAGES=("fr","en")

def cases():
    rows=[]
    for topic in TOPICS:
        for i in range(8):
            # Different combinations and wording from the previous pilots.
            if topic=="linear_equation":
                a=2+i
                x=-(i+2) if i%2==0 else i+2
                b=17+3*i
                c=a*x-b
                expected=str(x)
                q={"fr":f"Quelle valeur de x vérifie {a}x - {b} = {c} ?",
                   "en":f"What value of x satisfies {a}x - {b} = {c}?"}
                key=[a,b,c]
            elif topic=="mean":
                values=[3+i,8+2*i,15+i,22+3*i]
                expected=str(Fraction(sum(values),4))
                nums=", ".join(map(str,values))
                q={"fr":f"Détermine la moyenne arithmétique des quatre nombres {nums}.",
                   "en":f"Determine the arithmetic mean of the four numbers {nums}."}
                key=values
            elif topic=="fraction_addition":
                d=3+i
                a=Fraction(2,d)
                b=Fraction(3,d+3)
                expected=str(a+b)
                q={"fr":f"Quelle est la somme exacte de {a} et {b} sous forme simplifiée ?",
                   "en":f"What is the exact sum of {a} and {b} in simplest form?"}
                key=[str(a),str(b)]
            else:
                m=2+i
                v=Fraction(2*i+3,2)
                expected=str(Fraction(m,2)*v*v)+" J"
                q={"fr":f"Un objet de {m} kg se déplace à {float(v):.1f} m/s. Quelle est son énergie cinétique ?",
                   "en":f"An object of mass {m} kg moves at {float(v):.1f} m/s. What is its kinetic energy?"}
                key=[m,str(v)]
            problem_id=hashlib.sha256(json.dumps([topic,key],separators=(",",":")).encode()).hexdigest()
            for lang in LANGUAGES:
                suffix=" Écris uniquement Réponse : valeur." if lang=="fr" else " Write only Answer: value."
                row={"problem_id":problem_id,"topic":topic,"language":lang,
                     "prompt":q[lang]+suffix,"expected":expected,"training_eligible":False}
                row["id"]=hashlib.sha256(json.dumps(row,sort_keys=True,ensure_ascii=False).encode()).hexdigest()
                rows.append(row)
    if len(rows)!=64 or len({r["problem_id"] for r in rows})!=32 or len({r["id"] for r in rows})!=64:
        raise RuntimeError("Unexpected benchmark size")
    return rows

def score(row,raw):
    answer=normalize(raw)
    value=_answer(answer,row["topic"])
    return {"id":row["id"],"problem_id":row["problem_id"],"topic":row["topic"],
            "language":row["language"],"raw":raw,"answer":answer,
            "format_valid":value is not None,
            "correct":value is not None and value==_answer(row["expected"],row["topic"])}

def summarize(records):
    trusted=cases()
    if [r["id"] for r in records]!=[r["id"] for r in trusted]:
        raise ValueError("Incomplete or mismatched benchmark")
    checked=[score(row,r["raw"]) for row,r in zip(trusted,records)]
    def count(group):
        return {"total":len(group),"correct":sum(r["correct"] for r in group),
                "format_valid":sum(r["format_valid"] for r in group)}
    pairs={}
    for r in checked:
        pairs.setdefault(r["problem_id"],[]).append(r)
    return {"overall":count(checked),
            "by_topic":{t:count([r for r in checked if r["topic"]==t]) for t in TOPICS},
            "by_language":{l:count([r for r in checked if r["language"]==l]) for l in LANGUAGES},
            "unique_problems":len(pairs),
            "both_languages_correct":sum(all(r["correct"] for r in v) for v in pairs.values()),
            "records":checked,"automatic_promotion":False,
            "scope":"small internal format-shift holdout; translations correlated; final-answer scoring only"}

async def evaluate(student):
    records=[]
    for row in cases():
        response=await student.generate(ModelRequest(row["prompt"],80))
        records.append({"id":row["id"],"raw":response.text})
    return summarize(records)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--adapter",type=Path,required=True)
    p.add_argument("--adapter-sha256",required=True)
    p.add_argument("--base-sha256",required=True)
    p.add_argument("--output",type=Path,required=True)
    p.add_argument("--allow-download",action="store_true")
    p.add_argument("--confirm-evaluation",action="store_true")
    args=p.parse_args()
    if not args.confirm_evaluation:
        p.error("Explicit evaluation permission required")
    if args.output.exists():
        p.error("Refusing to overwrite report")
    from .sapiens_cpu import CPUModel
    student=CPUModel(MODEL,REVISION,args.allow_download,device="cpu")
    restore(student,args.adapter,adapter_sha256=args.adapter_sha256,base_sha256=args.base_sha256)
    result=asyncio.run(evaluate(student))
    result.update(model=MODEL,revision=REVISION,adapter_sha256=args.adapter_sha256,
                  benchmark_sha256=hashlib.sha256(json.dumps(cases(),sort_keys=True,ensure_ascii=False).encode()).hexdigest())
    with args.output.open("x",encoding="utf-8") as f:
        json.dump(result,f,indent=2,ensure_ascii=False)
    print(json.dumps({k:v for k,v in result.items() if k!="records"},indent=2))

if __name__=="__main__":
    main()
