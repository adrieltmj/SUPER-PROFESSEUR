"""Bounded second LOGOS CPU experiment. No automatic promotion."""
import argparse
import asyncio
import hashlib
import json
import time
from pathlib import Path
from .contracts import ModelRequest
from .logos_teacher import pack_curriculum, verified_examples, TOPICS, LANGUAGES
from .logos_adaptive import plan, _answer
from .logos_neural import extract_answer
from .sapiens_training import MODEL, REVISION, train, encode, tensor_digest

EXAMPLES=96
EPOCHS=3
LR=0.0005
TOKEN_BUDGET=24576

def prompt(row):
    suffix="Réponds uniquement avec la valeur finale." if row["language"]=="fr" else "Reply with only the final value."
    if row["topic"]=="kinetic_energy":
        suffix+=" Indique J." if row["language"]=="fr" else " Include J."
    return row["prompt"]+"\n"+suffix

def normalize(text):
    value=extract_answer(text).strip()
    if value.endswith("."):
        value=value[:-1].strip()
    if value.lower().startswith("x=") or value.lower().startswith("x ="):
        value=value.split("=",1)[1].strip()
    if value.count(",")==1 and "." not in value:
        value=value.replace(",",".")
    return value

def subset(split):
    rows=verified_examples(pack_curriculum()[split],split)
    return [r for t in TOPICS for l in LANGUAGES
            for r in [x for x in rows if x["topic"]==t and x["language"]==l][:2]]

async def probe(student, rows):
    result=[]
    for r in rows:
        response=await student.generate(ModelRequest(prompt(r),32))
        raw=response.text
        answer=normalize(raw)
        value=_answer(answer,r["topic"])
        result.append({"id":r["id"],"topic":r["topic"],"language":r["language"],
                       "raw":raw,"answer":answer,"correct":value is not None and value==_answer(r["expected"],r["topic"])})
    return result

def run(output,allow_download=False):
    from .sapiens_cpu import CPUModel
    from safetensors.torch import save_file,load_file
    started=time.monotonic()
    root=Path(output)
    root.mkdir(parents=True,exist_ok=False)
    student=CPUModel(MODEL,REVISION,allow_download,device="cpu")
    dev,transfer=subset("validation"),subset("transfer")
    before=asyncio.run(probe(student,dev))
    test_before=asyncio.run(probe(student,transfer))
    selected=plan({r["id"]:r["answer"] for r in before},EXAMPLES)["selected"]
    rows=[{"prompt":prompt(r),"chosen":r["expected"]} for r in selected]
    encoded=[encode(student.tokenizer,r) for r in rows]
    tokens=sum(len(x) for x,_ in encoded)
    supervised=sum(sum(v!=-100 for v in y) for _,y in encoded)
    if tokens*EPOCHS>TOKEN_BUDGET:
        raise ValueError("Training token budget exceeded")
    manifest={"selected_ids":[r["id"] for r in selected],"examples":len(rows),
              "epochs":EPOCHS,"input_tokens_all_epochs":tokens*EPOCHS,
              "supervised_tokens_all_epochs":supervised*EPOCHS,"token_budget":TOKEN_BUDGET,
              "rows_sha256":hashlib.sha256(json.dumps(rows,sort_keys=True,ensure_ascii=False).encode()).hexdigest(),
              "strategy":"adaptive_short_answer","held_out_used":False}
    adapters,stats=train(student,rows,epochs=EPOCHS,lr=LR)
    path=root/"experimental_adapter.safetensors"
    save_file({n:p.detach().cpu().contiguous() for n,p in adapters.items()},str(path),
              metadata={"model":MODEL,"revision":REVISION,"status":"experimental"})
    if tensor_digest(load_file(str(path)))!=stats["adapter_after_sha256"]:
        raise RuntimeError("Adapter integrity mismatch")
    (root/"training.json").write_text(json.dumps({"manifest":manifest,"training":stats},indent=2),encoding="utf-8")
    after=asyncio.run(probe(student,dev))
    test_after=asyncio.run(probe(student,transfer))
    def metrics(a,b):
        return {"before_correct":sum(r["correct"] for r in a),"after_correct":sum(r["correct"] for r in b),
                "total":len(a),"gains":sum(not x["correct"] and y["correct"] for x,y in zip(a,b)),
                "regressions":sum(x["correct"] and not y["correct"] for x,y in zip(a,b))}
    report={"model":MODEL,"revision":REVISION,"device":"cpu","manifest":manifest,"training":stats,
            "development":{"before":before,"after":after,"comparison":metrics(before,after)},
            "transfer":{"before":test_before,"after":test_after,"comparison":metrics(test_before,test_after)},
            "seconds":time.monotonic()-started,"automatic_promotion":False,
            "scope":"Short answer pilot; changed protocol; compare paired results within this run only."}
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
