"""LOGOS neural pilot: verified teaching data -> existing bounded SAPIENS LoRA.
Explicit operator-only execution. No remote API, GPU provisioning or promotion.
"""
import argparse
import asyncio
import inspect
import json
import re
import time
from pathlib import Path
from .contracts import ModelRequest
from .providers import ProviderError
from .logos_adaptive import plan, _answer
from .logos_distillation import prepare
from .logos_teacher import pack_curriculum, verified_examples

def extract_answer(text):
    if type(text) is not str or len(text)>4096:
        return ""
    # Accept a short final answer, not arbitrary expressions or executable code.
    matches=re.findall(r"(?:Réponse|Answer)\s*:\s*([^\n]+)",text,re.IGNORECASE)
    final=(matches[-1] if matches else text).strip()
    return final if len(final)<=128 else ""

async def evaluate(model,split):
    if split not in ("validation","transfer"):
        raise ValueError("Invalid evaluation split")
    rows=verified_examples(pack_curriculum()[split],split)
    predictions={}
    records=[]
    for row in rows:
        try:
            response=await model.generate(ModelRequest(row["prompt"],64))
            answer=extract_answer(response.text)
            completed=True
        except ProviderError:
            answer=""
            completed=False
        predictions[row["id"]]=answer
        actual=_answer(answer,row["topic"])
        expected=_answer(row["expected"],row["topic"])
        records.append({"id":row["id"],"topic":row["topic"],"language":row["language"],
                        "answer":answer,"correct":actual is not None and actual==expected,
                        "completed":completed})
    return predictions,{"total":len(records),"completed":sum(r["completed"] for r in records),
                        "correct":sum(r["correct"] for r in records),"records":records}

def training_inputs(tokenizer,predictions,examples=32,token_budget=16384,strategy="adaptive"):
    from .sapiens_training import encode as trainer_encode
    compiled=prepare(tokenizer,predictions,examples=examples,token_budget=token_budget,strategy=strategy)
    chosen=plan(predictions if strategy=="adaptive" else {},examples)["selected"]
    if len(chosen)!=len(compiled["rows"]):
        raise ValueError("Compilation count mismatch")
    for row,encoded in zip(chosen,compiled["rows"]):
        inputs,labels=trainer_encode(tokenizer,row)
        if row["id"]!=encoded["id"] or inputs!=encoded["input_ids"] or labels!=encoded["labels"]:
            raise ValueError("Trainer and LOGOS tokenization mismatch")
    return chosen,compiled["manifest"]

def paired(before,after):
    if before["total"]!=48 or after["total"]!=48:
        raise ValueError("Incomplete evaluation")
    if [r["id"] for r in before["records"]]!=[r["id"] for r in after["records"]]:
        raise ValueError("Evaluation case mismatch")
    return {"before_correct":before["correct"],"after_correct":after["correct"],
            "gains":sum(not x["correct"] and y["correct"] for x,y in zip(before["records"],after["records"])),
            "regressions":sum(x["correct"] and not y["correct"] for x,y in zip(before["records"],after["records"])),
            "complete":before["completed"]==after["completed"]==48}

def run_pilot(output,*,device="cpu",allow_download=False,examples=32,token_budget=16384,strategy="adaptive"):
    from .sapiens_cpu import CPUModel
    from .sapiens_training import MODEL, REVISION, train
    from safetensors.torch import save_file
    if device not in ("cpu","cuda"):
        raise ValueError("Invalid device")
    if device=="cuda" and "device" not in inspect.signature(CPUModel).parameters:
        raise RuntimeError("CUDA integration branch required; refusing CPU fallback")
    started=time.monotonic()
    root=Path(output)
    root.mkdir(parents=True,exist_ok=False)
    kwargs={"device":device} if "device" in inspect.signature(CPUModel).parameters else {}
    student=CPUModel(MODEL,REVISION,allow_download,**kwargs)
    if next(student.model.parameters()).device.type!=device:
        raise RuntimeError("Unexpected model device")
    predictions,before=asyncio.run(evaluate(student,"validation"))
    if before["completed"]!=48:
        raise RuntimeError("Incomplete development diagnostic")
    chosen,manifest=training_inputs(student.tokenizer,predictions,examples,token_budget,strategy)
    # Transfer evaluation is never used for lesson selection.
    _,transfer_before=asyncio.run(evaluate(student,"transfer"))
    if transfer_before["completed"]!=48:
        raise RuntimeError("Incomplete transfer diagnostic")
    train_started=time.monotonic()
    adapters,stats=train(student,chosen)
    training_seconds=time.monotonic()-train_started
    tmp=root/"adapter.tmp"
    save_file({n:p.detach().cpu().contiguous() for n,p in adapters.items()},str(tmp),
              metadata={"model":MODEL,"revision":REVISION,"status":"experimental"})
    tmp.replace(root/"experimental_adapter.safetensors")
    pending=root/"pending_review.json"
    pending.write_text(json.dumps({"manifest":manifest,"training":stats,"automatic_promotion":False},indent=2),encoding="utf-8")
    _,after=asyncio.run(evaluate(student,"validation"))
    _,transfer_after=asyncio.run(evaluate(student,"transfer"))
    report={"model":MODEL,"revision":REVISION,"device":device,
            "manifest":manifest,"training":stats,"training_performed":True,
            "timing":{"training_seconds":training_seconds,"pilot_seconds":time.monotonic()-started},
            "development":{"before":before,"after":after,"comparison":paired(before,after)},
            "transfer":{"before":transfer_before,"after":transfer_after,"comparison":paired(transfer_before,transfer_after)},
            "automatic_promotion":False,"external_quality_gate_passed":False,
            "scope":"controlled template pilot, not broad independent generalization"}
    tmp_report=root/"report.tmp"
    tmp_report.write_text(json.dumps(report,indent=2),encoding="utf-8")
    tmp_report.replace(root/"report.json")
    pending.unlink()
    return report

if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output",required=True,type=Path)
    parser.add_argument("--device",choices=("cpu","cuda"),default="cpu")
    parser.add_argument("--allow-download",action="store_true")
    parser.add_argument("--confirm-training",action="store_true")
    parser.add_argument("--examples",type=int,default=32)
    parser.add_argument("--token-budget",type=int,default=16384)
    parser.add_argument("--strategy",choices=("adaptive","uniform"),default="adaptive")
    args=parser.parse_args()
    if not args.confirm_training:
        parser.error("Explicit operator training permission required")
    result=run_pilot(args.output,device=args.device,allow_download=args.allow_download,
                     examples=args.examples,token_budget=args.token_budget,strategy=args.strategy)
    print(json.dumps({"development":result["development"]["comparison"],
                      "transfer":result["transfer"]["comparison"],"automatic_promotion":False},indent=2))
