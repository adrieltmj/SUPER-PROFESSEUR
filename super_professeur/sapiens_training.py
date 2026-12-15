"""Bounded CPU LoRA pilot on the original curriculum. Never promotes a model."""
import argparse
import asyncio
import hashlib
import json
import random
from pathlib import Path
from .sapiens_curriculum import generate,validate
from .sapiens_indexed import inspect
from .sapiens import ReasoningError
from .contracts import ModelRequest
from .providers import ProviderError

MODEL="HuggingFaceTB/SmolLM2-135M-Instruct"
REVISION="12fd25f77366fa6b3b4b768ec3050bf629380bac"
CORPUS="e0a300511fafa275c69c6e5c820f5e204bea43fa6c1736c91c2f18ee19fecf29"
SEED=20261222
RANK=8
ALPHA=16
BATCH=4
MAX_LENGTH=512
LR=0.001
OUTPUT_TOKENS=32

def encode(tokenizer,row):
    prefix=tokenizer.apply_chat_template([{"role":"user","content":row["prompt"]}],
                                         tokenize=True,add_generation_prompt=True)
    completion=tokenizer.encode(row["chosen"],add_special_tokens=False)
    if not completion or tokenizer.eos_token_id is None:raise ValueError("Missing completion or EOS")
    tail=completion+[tokenizer.eos_token_id]
    if len(prefix)+len(tail)>MAX_LENGTH:raise ValueError("Example exceeds token budget")
    return list(prefix)+tail,[-100]*len(prefix)+tail

def score(text,row):
    try:r=inspect(text,row["question"])
    except (ReasoningError,ValueError,TypeError,RecursionError):r={"status":"invalid"}
    return {"candidate":r["status"]=="candidate",
            "correct":r["status"]=="candidate" and r["answer"]==row["expected"],
            "exact_expression":isinstance(text,str) and text.strip()==row["chosen"]}

async def evaluate(model,rows):
    records=[]
    for row in rows:
        try:
            response=await model.generate(ModelRequest(row["prompt"],OUTPUT_TOKENS))
            text=response.text;completed=True
        except ProviderError:text="";completed=False
        records.append({"id":row["id"],"family":row["family"],"language":row["language"],
                        "completed":completed,"output":text,**score(text,row)})
    return {"total":len(records),"correct":sum(r["correct"] for r in records),
            "candidates":sum(r["candidate"] for r in records),
            "exact_expressions":sum(r["exact_expression"] for r in records),
            "completed":sum(r["completed"] for r in records),"records":records}

def compare(before,after):
    checks={}
    for name in ("validation","transfer"):
        b,a=before[name],after[name]
        expected=48
        checks[name+"_complete"]=b["total"]==a["total"]==b["completed"]==a["completed"]==expected
        checks[name+"_same_cases"]=[r["id"] for r in b["records"]]==[r["id"] for r in a["records"]]
        checks[name+"_no_regression"]=all(not x["correct"] or y["correct"] for x,y in zip(b["records"],a["records"]))
    checks["validation_gain"]=after["validation"]["correct"]>before["validation"]["correct"]
    checks["transfer_gain"]=after["transfer"]["correct"]>before["transfer"]["correct"]
    checks["validation_at_least_36"]=after["validation"]["correct"]>=36
    checks["transfer_at_least_36"]=after["transfer"]["correct"]>=36
    return {"checks":checks,"pilot_quality_passed":all(checks.values()),
            "external_quality_gate_passed":False,"automatic_promotion":False}

def attach(model,torch):
    from torch import nn
    class Adapter(nn.Module):
        def __init__(self,base):
            super().__init__()
            self.base=base
            self.a=nn.Parameter(torch.empty(RANK,base.in_features))
            self.b=nn.Parameter(torch.zeros(base.out_features,RANK))
            nn.init.kaiming_uniform_(self.a,a=5**0.5)
        def forward(self,x):
            return self.base(x)+(x @ self.a.T @ self.b.T)*(ALPHA/RANK)
    for p in model.parameters():p.requires_grad_(False)
    targets=[(name,module) for name,module in model.named_modules()
             if name.rsplit(".",1)[-1] in ("q_proj","v_proj") and isinstance(module,nn.Linear)]
    if not 1<=len(targets)<=100:raise ValueError("Unexpected attention layout")
    for name,module in targets:
        parent,leaf=name.rsplit(".",1)
        setattr(model.get_submodule(parent),leaf,Adapter(module))
    adapters={name:p for name,p in model.named_parameters() if p.requires_grad}
    if not adapters or any(not name.endswith((".a",".b")) for name in adapters):
        raise ValueError("Unexpected trainable parameter")
    return adapters

def tensor_digest(parameters):
    h=hashlib.sha256()
    for name,p in sorted(parameters.items()):
        h.update(name.encode()+b"\0")
        h.update(str(tuple(p.shape)).encode()+b"\0")
        h.update(p.detach().cpu().contiguous().numpy().tobytes())
    return h.hexdigest()

def train(cpu,rows,existing_adapters=None,*,method_weight=0.0,curriculum_schedule=False,early_stop=False):
    from .sapiens_method_learning import validate_weight
    method_weight=validate_weight(method_weight)
    if type(curriculum_schedule) is not bool:raise ValueError("Invalid schedule flag")
    schedule_manifest=None
    if curriculum_schedule:
        from .sapiens_difficulty import schedule
        planned_order,schedule_manifest=schedule(rows)
    if type(early_stop) is not bool:raise ValueError("Invalid early stop flag")
    selection=None
    selection_manifest=None
    best_snapshot=None
    stopped=False
    if early_stop:
        from .sapiens_curriculum_v3 import generate as generate_v3
        from .sapiens_checkpoint_selection import partition,grade,Selection,CHECK_INTERVAL
        if rows!=generate_v3()["train"]:raise ValueError("Early stopping requires canonical V3 training")
        development=partition()["development"]
        selection=Selection()
    rejected_rows=None
    if method_weight:
        from .sapiens_method_learning import prepare_pairs,objective
        rejected_rows=prepare_pairs(rows)
    torch=cpu.torch
    torch.manual_seed(SEED)
    model=cpu.model
    adapters=attach(model,torch) if existing_adapters is None else existing_adapters
    actual={n:p for n,p in model.named_parameters() if p.requires_grad}
    if set(actual)!=set(adapters) or any(actual[n] is not adapters[n] for n in actual):raise ValueError("Unexpected trainable parameters")
    frozen={n:p for n,p in model.named_parameters() if not p.requires_grad}
    base_before=tensor_digest(frozen);before=tensor_digest(adapters)
    optimizer=torch.optim.AdamW(list(adapters.values()),lr=LR)
    encoded=[encode(cpu.tokenizer,r) for r in rows]
    rejected_encoded=[encode(cpu.tokenizer,r) for r in rejected_rows] if rejected_rows is not None else None
    if curriculum_schedule:
        order=planned_order
    else:
        order=list(range(len(encoded)));random.Random(SEED).shuffle(order)
    pad=cpu.tokenizer.pad_token_id
    if pad is None:pad=cpu.tokenizer.eos_token_id
    losses=[]
    ranking_losses=[]
    model.train()
    try:
        for start in range(0,len(order),BATCH):
            batch=[encoded[i] for i in order[start:start+BATCH]]
            length=max(len(x) for x,_ in batch)
            inputs=torch.tensor([x+[pad]*(length-len(x)) for x,_ in batch])
            labels=torch.tensor([y+[-100]*(length-len(y)) for _,y in batch])
            attention=torch.tensor([[1]*len(x)+[0]*(length-len(x)) for x,_ in batch])
            optimizer.zero_grad(set_to_none=True)
            chosen=model(input_ids=inputs,attention_mask=attention,labels=labels,use_cache=False)
            loss=chosen.loss
            if rejected_encoded is not None:
                rb=[rejected_encoded[i] for i in order[start:start+BATCH]]
                rl=max(len(x) for x,_ in rb)
                ri=torch.tensor([x+[pad]*(rl-len(x)) for x,_ in rb])
                ry=torch.tensor([y+[-100]*(rl-len(y)) for _,y in rb])
                ra=torch.tensor([[1]*len(x)+[0]*(rl-len(x)) for x,_ in rb])
                rejected=model(input_ids=ri,attention_mask=ra,use_cache=False)
                loss,rank=objective(torch,chosen,rejected,labels,ry,method_weight)
                ranking_losses.append(float(rank.detach()))
            else:
                del chosen
            if not torch.isfinite(loss):raise RuntimeError("Nonfinite training loss")
            loss.backward()
            torch.nn.utils.clip_grad_norm_(list(adapters.values()),1.0,error_if_nonfinite=True)
            optimizer.step()
            losses.append(float(loss.detach()))
            if selection is not None and len(losses)%CHECK_INTERVAL==0:
                # Inference is diagnostic only, never an optimizer input.
                del loss
                if rejected_encoded is not None:
                    del chosen,rejected,rank
                optimizer.zero_grad(set_to_none=True)
                model.eval()
                try:
                    with torch.no_grad():
                        report=asyncio.run(evaluate(cpu,development))
                    improved,halt=selection.observe(len(losses),grade(development,report))
                    selection.history[-1]["adapter_sha256"]=tensor_digest(adapters)
                    selection.history[-1]["observations"]=report
                    if improved:best_snapshot={n:p.detach().clone() for n,p in adapters.items()}
                finally:model.train()
                if halt and len(losses)<len(order)//BATCH:
                    stopped=True
                    break
    finally:model.eval()
    if selection is not None:
        if best_snapshot is None:raise RuntimeError("No development checkpoint")
        with torch.no_grad():
            for n,p in adapters.items():p.copy_(best_snapshot[n])
        selection_manifest=selection.manifest(development,len(losses),stopped)
        expected=next(x["adapter_sha256"] for x in selection.history if x["step"]==selection.best_step)
        if tensor_digest(adapters)!=expected:raise RuntimeError("Checkpoint restoration mismatch")
    after=tensor_digest(adapters)
    base_after=tensor_digest(frozen)
    if before==after or base_before!=base_after:raise RuntimeError("Parameter integrity check failed")
    return adapters,{"optimizer_steps":len(losses),"examples":min(len(rows),len(losses)*BATCH),"epochs":1 if not stopped else 0,
                     "trainable_parameters":sum(p.numel() for p in adapters.values()),
                     "frozen_parameters":sum(p.numel() for p in frozen.values()),
                     "adapter_before_sha256":before,"adapter_after_sha256":after,
                     "base_before_sha256":base_before,"base_after_sha256":base_after,
                     "weights_changed":True,"base_unchanged":True,"losses":losses,
                     "method_weight":method_weight,"ranking_losses":ranking_losses,
                     "curriculum_schedule":schedule_manifest,"checkpoint_selection":selection_manifest,
                     "planned_examples":len(rows),"partial_epoch":stopped}

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--allow-download",action="store_true")
    parser.add_argument("--generalization-check",action="store_true",help="Run paired synthetic robustness evaluation")
    parser.add_argument("--curriculum-v2",action="store_true",help="Use expanded synthetic composition curriculum")
    parser.add_argument("--error-replay",action="store_true",help="Optional training-only targeted replay")
    parser.add_argument("--output",type=Path,required=True)
    args=parser.parse_args()
    if not args.allow_download:parser.error("Explicit model download permission required")
    if args.generalization_check and not args.curriculum_v2:
        parser.error("Generalization check requires curriculum V2")
    if args.curriculum_v2 and args.error_replay:
        parser.error("V2 replay requires a separate validated protocol")
    if args.curriculum_v2:
        from .sapiens_curriculum_v2 import generate as generate_v2, validate as validate_v2
        splits=generate_v2();manifest=validate_v2(splits)
    else:
        splits=generate();manifest=validate(splits)
        if manifest["corpus_sha256"]!=CORPUS:raise ValueError("Pinned corpus mismatch")
    from .sapiens_cpu import CPUModel
    from safetensors.torch import save_file
    cpu=CPUModel(MODEL,REVISION,True)
    before={k:asyncio.run(evaluate(cpu,splits[k])) for k in ("validation","transfer")}
    robustness_rows=None
    robustness_before=None
    if args.generalization_check:
        from .sapiens_generalization import generate as generalization_suite
        robustness_rows=generalization_suite()
        robustness_before=asyncio.run(evaluate(cpu,robustness_rows))
    train_rows=splits["train"]
    replay=None
    if args.error_replay:
        from .sapiens_error_replay import prepare_replay
        observations=asyncio.run(evaluate(cpu,train_rows))
        train_rows,replay=prepare_replay(observations)
    adapters,training=train(cpu,train_rows)
    after={k:asyncio.run(evaluate(cpu,splits[k])) for k in ("validation","transfer")}
    quality=compare(before,after)
    robustness=None
    if robustness_rows is not None:
        from .sapiens_generalization import compare as compare_robustness
        robustness=compare_robustness(robustness_before,asyncio.run(evaluate(cpu,robustness_rows)))
    args.output.mkdir(parents=True,exist_ok=True)
    save_file({n:p.detach().cpu().contiguous() for n,p in adapters.items()},
              str(args.output/"experimental_adapter.safetensors"),
              metadata={"model":MODEL,"revision":REVISION,"rank":str(RANK),"alpha":str(ALPHA)})
    report={"model":MODEL,"revision":REVISION,"corpus_sha256":manifest["corpus_sha256"],"curriculum_version":manifest["version"],"training":training,"error_replay":replay,
            "before":before,"after":after,"quality":quality,"robustness":robustness,"training_performed":True,
            "scope":"small synthetic pilot; no external benchmark or independent semantic review"}
    (args.output/"report.json").write_text(json.dumps(report,indent=2),encoding="utf-8")
    print(json.dumps({"training":{k:v for k,v in training.items() if k!="losses"},
                      "before":{k:{n:v for n,v in r.items() if n!="records"} for k,r in before.items()},
                      "after":{k:{n:v for n,v in r.items() if n!="records"} for k,r in after.items()},
                      "quality":quality},indent=2))
    return 0 if quality["pilot_quality_passed"] and (robustness is None or robustness["synthetic_robustness_passed"]) else 1

if __name__=="__main__":raise SystemExit(main())
