"""V5 bounded teacher-driven learning experiment starting from retained V3.

One explicitly authorized CPU cycle, no scheduled or automatic promotion.
"""
import argparse
import asyncio
import json
import time
from pathlib import Path
from .contracts import ModelRequest
from .logos_deep_learning import diagnostic_rows,plan_cycle,final_gate,score,verify_work
from .logos_reasoning_pilot import curriculum
from .logos_expansion import BASE_SHA,V3_SHA,load_previous
from .logos_retention import restore,retention
from .sapiens_training import MODEL,REVISION,train,tensor_digest

async def probe(student,rows):
    records=[]
    for row in rows:
        raw=(await student.generate(ModelRequest(row["prompt"],80))).text
        records.append({**score(row,raw),"raw":raw})
    return records

def as_predictions(rows):
    return {r["id"]:r["raw"] for r in rows}

def run(output,previous,allow_download=False,device="cpu"):
    if device not in ("cpu","cuda"):
        raise ValueError("Invalid device")
    from .sapiens_cpu import CPUModel
    from safetensors.torch import save_file,load_file
    started=time.monotonic()
    root=Path(output)
    root.mkdir(parents=True,exist_ok=False)
    prior=load_previous(previous)
    student=CPUModel(MODEL,REVISION,allow_download,device=device)
    restore(student,Path(previous)/"experimental_adapter.safetensors",adapter_sha256=V3_SHA,base_sha256=BASE_SHA)
    old=curriculum()
    splits=("development","transfer")
    old_before={s:asyncio.run(probe(student,old[s])) for s in splits}
    for s in splits:
        if as_predictions(old_before[s])!=as_predictions(prior[s]["after"]):
            raise RuntimeError("Restored V3 outputs differ")
    new={s:diagnostic_rows(s) for s in splits}
    new_before={s:asyncio.run(probe(student,new[s])) for s in splits}
    plan=plan_cycle(as_predictions(new_before["development"]),new_count=48,
                    replay_count=96,epochs=1,token_budget=32768,tokenizer=student.tokenizer)
    adapters,stats=train(student,plan["rows"],epochs=1,lr=0.0001,
                         resume={"adapter_sha256":V3_SHA,"base_sha256":BASE_SHA})
    path=root/"experimental_adapter.safetensors"
    save_file({n:p.detach().cpu().contiguous() for n,p in adapters.items()},str(path),
              metadata={"model":MODEL,"revision":REVISION,"status":"experimental"})
    integrity=tensor_digest(load_file(str(path)))==stats["adapter_after_sha256"] and stats["base_after_sha256"]==BASE_SHA
    if not integrity:
        raise RuntimeError("Parameter integrity failure")
    (root/"training.json").write_text(json.dumps({"manifest":plan["manifest"],"training":stats},indent=2),encoding="utf-8")
    old_after={s:asyncio.run(probe(student,old[s])) for s in splits}
    new_after={s:asyncio.run(probe(student,new[s])) for s in splits}
    def convert(x):
        return {s:as_predictions(x[s]) for s in splits}
    gate=final_gate(convert(old_before),convert(old_after),convert(new_before),convert(new_after),integrity=integrity)
    preserved=retention(prior,{s:{"after":old_after[s]} for s in splits})
    gate["checks"]["old_traces_retained"]=preserved["no_observed_regression"]
    gate["eligible_for_manual_review"]=all(gate["checks"].values())
    report={"model":MODEL,"revision":REVISION,"manifest":plan["manifest"],"training":stats,
            "device":device,"diagnosis":plan["diagnosis"],"old_before":old_before,"old_after":old_after,
            "new_before":new_before,"new_after":new_after,
            "new_trace_certification":{s:[verify_work(row,r["raw"]) for row,r in zip(new[s],new_after[s])] for s in splits},
            "retention":preserved,"gate":gate,"seconds":time.monotonic()-started,
            "automatic_promotion":False,"scope":"small synthetic teacher-driven replay experiment; no general intelligence certification"}
    (root/"report.json").write_text(json.dumps(report,indent=2,ensure_ascii=False),encoding="utf-8")
    print(json.dumps(report,indent=2,ensure_ascii=False))
    return report

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--output",type=Path,required=True)
    p.add_argument("--previous",type=Path,required=True)
    p.add_argument("--allow-download",action="store_true")
    p.add_argument("--device",choices=("cpu","cuda"),default="cpu")
    p.add_argument("--confirm-training",action="store_true")
    a=p.parse_args()
    if not a.confirm_training:
        p.error("Explicit training permission required")
    run(a.output,a.previous,a.allow_download,a.device)
