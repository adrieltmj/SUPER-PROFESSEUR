"""LOGOS V3: worked derivations, interleaved unseen combinations, bounded CPU pilot.

New experiment from the same frozen base, not a continuation of V2 weights.
"""
import argparse
import asyncio
import hashlib
import json
import time
from fractions import Fraction
from pathlib import Path
from .contracts import ModelRequest
from .logos_adaptive import _answer
from .logos_intensive import normalize
from .sapiens_training import MODEL, REVISION, encode, train, tensor_digest

EXAMPLES=96
EPOCHS=3
TOKEN_BUDGET=49152
LR=0.0005

def curriculum():
    # Different input combinations in each partition, similar difficulty ranges.
    # Both translations of each mathematical problem stay in the same partition.
    result={s:[] for s in ("train","development","transfer")}
    for topic in ("linear_equation","mean"):
        for i in range(32):
            a=2+i%8
            b=2+(i//8)*3+(i%3)
            c=1+(i*7)%11
            if topic=="linear_equation":
                rhs=a*b+c
                answer=str(b)
                question=f"{a}x + {c} = {rhs}"
                work=f"{a}x = {rhs} - {c} = {a*b}; x = {a*b}/{a} = {b}."
            else:
                d=3+(i*5)%13
                answer=str(Fraction(a+b+d,3))
                question=f"{a}, {b}, {d}"
                work=f"({a} + {b} + {d}) / 3 = {a+b+d}/3 = {answer}."
            split="development" if i%8==1 else "transfer" if i%8==5 else "train"
            for lang in ("fr","en"):
                if topic=="linear_equation":
                    q=("Résous " if lang=="fr" else "Solve ")+question+"."
                else:
                    q=("Calcule la moyenne de " if lang=="fr" else "Find the mean of ")+question+"."
                suffix=" Montre le calcul puis écris Réponse : valeur." if lang=="fr" else " Show the calculation then write Answer: value."
                marker="Réponse : " if lang=="fr" else "Answer: "
                row={"topic":topic,"language":lang,"prompt":q+suffix,"chosen":work+"\n"+marker+answer,"expected":answer,"split":split}
                row["id"]=hashlib.sha256(json.dumps(row,sort_keys=True,ensure_ascii=False).encode()).hexdigest()
                result[split].append(row)
    allrows=sum(result.values(),[])
    if len({r["prompt"] for r in allrows})!=len(allrows):
        raise ValueError("Duplicate questions")
    if [len(result[s]) for s in result]!=[96,16,16]:
        raise ValueError("Unexpected curriculum size")
    return result

async def probe(student,rows):
    records=[]
    for r in rows:
        raw=(await student.generate(ModelRequest(r["prompt"],80))).text
        answer=normalize(raw)
        parsed=_answer(answer,r["topic"])
        records.append({"id":r["id"],"topic":r["topic"],"language":r["language"],
                        "raw":raw,"answer":answer,"format_valid":parsed is not None,
                        "correct":parsed is not None and parsed==_answer(r["expected"],r["topic"])})
    return records

def metrics(before,after):
    if [r["id"] for r in before]!=[r["id"] for r in after]:
        raise ValueError("Evaluation mismatch")
    return {"total":len(before),"before_correct":sum(r["correct"] for r in before),
            "after_correct":sum(r["correct"] for r in after),
            "before_format_valid":sum(r["format_valid"] for r in before),
            "after_format_valid":sum(r["format_valid"] for r in after),
            "gains":sum(not x["correct"] and y["correct"] for x,y in zip(before,after)),
            "regressions":sum(x["correct"] and not y["correct"] for x,y in zip(before,after))}

def run(output,allow_download=False):
    from .sapiens_cpu import CPUModel
    from safetensors.torch import save_file,load_file
    started=time.monotonic()
    root=Path(output)
    root.mkdir(parents=True,exist_ok=False)
    data=curriculum()
    student=CPUModel(MODEL,REVISION,allow_download,device="cpu")
    dev,transfer=data["development"],data["transfer"]
    before=asyncio.run(probe(student,dev))
    test_before=asyncio.run(probe(student,transfer))
    rows=data["train"]
    encoded=[encode(student.tokenizer,r) for r in rows]
    tokens=sum(len(x) for x,_ in encoded)*EPOCHS
    if tokens>TOKEN_BUDGET:
        raise ValueError("Token budget exceeded")
    adapters,stats=train(student,rows,epochs=EPOCHS,lr=LR)
    path=root/"experimental_adapter.safetensors"
    save_file({n:p.detach().cpu().contiguous() for n,p in adapters.items()},str(path),
              metadata={"model":MODEL,"revision":REVISION,"status":"experimental"})
    if tensor_digest(load_file(str(path)))!=stats["adapter_after_sha256"]:
        raise RuntimeError("Adapter digest mismatch")
    manifest={"examples":len(rows),"input_tokens_all_epochs":tokens,"token_budget":TOKEN_BUDGET,
              "supervised_tokens_all_epochs":sum(sum(v!=-100 for v in y) for _,y in encoded)*EPOCHS,
              "curriculum_sha256":hashlib.sha256(json.dumps(data,sort_keys=True,ensure_ascii=False).encode()).hexdigest(),
              "held_out_used":False}
    (root/"training.json").write_text(json.dumps({"manifest":manifest,"training":stats},indent=2),encoding="utf-8")
    after=asyncio.run(probe(student,dev))
    test_after=asyncio.run(probe(student,transfer))
    report={"model":MODEL,"revision":REVISION,"manifest":manifest,"training":stats,
            "development":{"before":before,"after":after,"comparison":metrics(before,after)},
            "transfer":{"before":test_before,"after":test_after,"comparison":metrics(test_before,test_after)},
            "seconds":time.monotonic()-started,"automatic_promotion":False,
            "scope":"two arithmetic families; new split and worked solutions; final answers scored, not proof validity"}
    (root/"report.json").write_text(json.dumps(report,indent=2,ensure_ascii=False),encoding="utf-8")
    print(json.dumps(report,indent=2,ensure_ascii=False))
    return report

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--output",required=True,type=Path)
    p.add_argument("--allow-download",action="store_true")
    p.add_argument("--confirm-training",action="store_true")
    a=p.parse_args()
    if not a.confirm_training:
        p.error("Explicit training permission required")
    run(a.output,a.allow_download)
