"""Offline V4 worker. Development selection only, never deployment."""
import argparse
import asyncio
import os
from pathlib import Path

from .sapiens_training import MODEL,REVISION,evaluate
from .sapiens_v3_model import V3Model
from .sapiens_v3_worker import atomic_json,save_snapshot
from .sapiens_v4_selection import Selector
from .sapiens_v4_trainer import schedule,train


def run(output,device,max_steps):
    batches,manifest=schedule()
    planned=len(batches) if max_steps is None else max_steps
    if type(planned) is not int or not 1<=planned<=len(batches):
        raise ValueError("Invalid step budget")
    selector=Selector(planned)
    output=Path(output)
    output.mkdir(exist_ok=False)
    snapshots=output/"snapshots"
    snapshots.mkdir()
    atomic_json(output/"schedule.json",manifest)
    def status(phase,**kw):
        atomic_json(output/"status.json",{"phase":phase,**kw})
    status("loading")
    provider=V3Model(MODEL,REVISION,allow_download=False)
    provider.place_for_evaluation(device)
    status("baseline")
    baseline=asyncio.run(evaluate(provider,selector.rows))
    atomic_json(output/"development-0000.json",baseline)
    selector.observe(0,baseline)
    atomic_json(output/"selection.json",selector.report())
    provider.model.to("cpu")
    if device=="cuda:0":provider.torch.cuda.empty_cache()
    def checkpoint(step,adapters):
        meta=save_snapshot(snapshots,adapters,step,manifest["schedule_sha256"])
        atomic_json(output/"latest-snapshot.json",{"step":step,**meta})
        status("training",last_saved_step=step)
        return meta["adapter_sha256"]
    def select(step,pin):
        status("development_evaluation",step=step)
        report=asyncio.run(evaluate(provider,selector.rows))
        atomic_json(output/f"development-{step:04d}.json",report)
        decision=selector.observe(step,report,pin)
        atomic_json(output/"selection.json",selector.report())
        return decision["stop"]
    adapters,training=train(provider,device=device,checkpoint=checkpoint,select=select,max_steps=planned)
    atomic_json(output/"training.json",training)
    selected=selector.report()["best"]
    result={"model":MODEL,"revision":REVISION,"training":training,"selection":selector.report(),
            "candidate_snapshot":None if selected["step"]==0 else
                f"snapshots/step-{selected['step']:04d}",
            "candidate_sha256":selected["adapter_sha256"],"independent_qualification":False,
            "optimizer_resume_supported":False,"automatic_promotion":False}
    atomic_json(output/"report.json",result)
    status("finished",selected_step=selected["step"],qualified=False)
    return 0


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--output",required=True,type=Path)
    p.add_argument("--device",required=True,choices=("cpu","cuda:0"))
    p.add_argument("--max-steps",type=int)
    p.add_argument("--execute",action="store_true")
    args=p.parse_args()
    if not args.execute:p.error("Explicit execution authorization required")
    if os.environ.get("HF_HUB_OFFLINE")!="1" or os.environ.get("TRANSFORMERS_OFFLINE")!="1":
        p.error("Offline environment required; use external process and cloud time limits")
    return run(args.output,args.device,args.max_steps)


if __name__=="__main__":raise SystemExit(main())
