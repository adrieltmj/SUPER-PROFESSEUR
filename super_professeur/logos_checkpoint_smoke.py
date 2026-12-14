"""Small real-checkpoint CPU diagnostic; not the full LOGOS benchmark."""
import argparse
import asyncio
import json
import time
from pathlib import Path
from .contracts import ModelRequest
from .logos_teacher import pack_curriculum,verified_examples,TOPICS,LANGUAGES
from .logos_adaptive import _answer
from .logos_neural import extract_answer,training_inputs
from .sapiens_training import MODEL,REVISION,train

async def probe(student,rows):
    result=[]
    for r in rows:
        response=await student.generate(ModelRequest(r["prompt"],32))
        answer=extract_answer(response.text)
        value=_answer(answer,r["topic"])
        result.append({"id":r["id"],"answer":answer,
                       "correct":value is not None and value==_answer(r["expected"],r["topic"])})
    return result

def subset(split):
    rows=verified_examples(pack_curriculum()[split],split)
    return [next(r for r in rows if r["topic"]==t and r["language"]==l)
            for t in TOPICS for l in LANGUAGES]

def run(output,allow_download=False):
    from .sapiens_cpu import CPUModel
    from safetensors.torch import save_file
    started=time.monotonic()
    root=Path(output)
    root.mkdir(parents=True,exist_ok=False)
    student=CPUModel(MODEL,REVISION,allow_download,device="cpu")
    dev,transfer=subset("validation"),subset("transfer")
    before=asyncio.run(probe(student,dev))
    test_before=asyncio.run(probe(student,transfer))
    rows,manifest=training_inputs(student.tokenizer,{r["id"]:r["answer"] for r in before},examples=8,token_budget=4096)
    adapters,stats=train(student,rows)
    save_file({n:p.detach().cpu().contiguous() for n,p in adapters.items()},
              str(root/"experimental_adapter.safetensors"),
              metadata={"model":MODEL,"revision":REVISION,"status":"experimental"})
    after=asyncio.run(probe(student,dev))
    test_after=asyncio.run(probe(student,transfer))
    report={"model":MODEL,"revision":REVISION,"device":"cpu","manifest":manifest,
            "training":stats,"development":{"before":before,"after":after},
            "transfer":{"before":test_before,"after":test_after},
            "seconds":time.monotonic()-started,"automatic_promotion":False,
            "scope":"8 train examples and 8 probes per split; not the full benchmark"}
    (root/"report.json").write_text(json.dumps(report,indent=2),encoding="utf-8")
    print(json.dumps(report,indent=2))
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
