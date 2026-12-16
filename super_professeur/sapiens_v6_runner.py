"""V6 stage 09: opt-in CPU runner. Importing this module never starts work."""
import argparse
import multiprocessing
import math
import platform
import signal
import sys
import tempfile
import time
from contextlib import contextmanager
from pathlib import Path
from .sapiens_curriculum import digest
from .sapiens_training import MODEL,REVISION,SEED,encode,tensor_digest
from .sapiens_method_learning import mean_logprob
from .sapiens_v3_runner import resource_check,restore,write
from .sapiens_v4_runner import snapshot,restore_snapshot,tensors
from .sapiens_v5_runner import unpack_source,perturbation_restore
from .sapiens_independent import read,validate_hash
from .sapiens_v5_audit import evidence
from .sapiens_v6_error_audit import audit_experiment,verify_historical_audit
from .sapiens_v6_curriculum import sources,MICRO_BATCHES
from .sapiens_v6_repetition import generate as contrasts
from .sapiens_v6_retention import RetentionGate,probes
from .sapiens_v6_objective import objective
from .sapiens_v6_experiment import (experiment,preflight,audit_step,compare_trials,
    TOTAL_SECONDS,ARM_SECONDS,STEPS,CLIP_NORM)

class BudgetExceeded(RuntimeError):pass

def check_deadline(deadline):
    if time.monotonic()>=deadline:raise BudgetExceeded("Time budget exhausted")

@contextmanager
def watchdog(seconds):
    """POSIX main-thread guard; native operations may delay signal delivery."""
    if not hasattr(signal,"setitimer"):raise RuntimeError("POSIX watchdog required")
    if signal.getitimer(signal.ITIMER_REAL)!=(0.0,0.0):raise RuntimeError("Existing watchdog")
    def expire(*args):raise BudgetExceeded("Global watchdog expired")
    old=signal.signal(signal.SIGALRM,expire)
    try:
        signal.setitimer(signal.ITIMER_REAL,seconds)
        yield
    finally:
        signal.setitimer(signal.ITIMER_REAL,0)
        signal.signal(signal.SIGALRM,old)

def protocol_plan(protocol):
    if protocol=="legacy":return experiment()
    if protocol=="reinforced":
        from .sapiens_v6_reinforced import reinforced_plan
        return reinforced_plan()
    raise ValueError("Unknown protocol")

def authorize(mode,confirmation,commitment,protocol="legacy"):
    if protocol=="reinforced":
        if mode=="train":
            from .sapiens_v6_r2_approval import authorize_r2
            authorize_r2(confirmation,commitment)
        elif mode!="preflight" or confirmation!="PREFLIGHT-V6-R1":
            raise ValueError("Explicit R1 diagnostic confirmation required")
        if commitment!=digest(protocol_plan(protocol)):raise ValueError("Experiment commitment mismatch")
        return
    if protocol!="legacy":raise ValueError("Unknown protocol")
    if mode not in ("preflight","train") or confirmation!=("PREFLIGHT-V6" if mode=="preflight" else "TRAIN-V6"):
        raise ValueError("Explicit matching confirmation required")
    if commitment!=digest(experiment()):raise ValueError("Experiment commitment mismatch")

def prepare(tokenizer,protocol="legacy"):
    if protocol=="reinforced":
        from .sapiens_v6_reinforced import prepare_reinforced
        return prepare_reinforced(tokenizer)
    if protocol!="legacy":raise ValueError("Unknown protocol")
    report=preflight(tokenizer)
    lookup={(s,r["id"]):r for s,rows in sources().items() for r in rows}
    pairs={r["id"]:r for r in contrasts()}
    entries=[]
    for e in experiment()["entries"]:
        pos=[encode(tokenizer,lookup[x["source"],x["id"]]) for x in e["batch"]]
        neg=[encode(tokenizer,{**pairs[x["pair_id"]],"chosen":pairs[x["pair_id"]]["rejected"]}) for x in e["pairs"]]
        entries.append((pos,neg))
    return report,entries

def runtime_identity(cpu):
    import transformers
    tokenizer=cpu.tokenizer
    if not tokenizer.is_fast:raise ValueError("Fast tokenizer required for fingerprint")
    token_hash=digest({"backend":tokenizer.backend_tokenizer.to_str(),"chat_template":tokenizer.chat_template,
                       "eos":tokenizer.eos_token_id,"pad":tokenizer.pad_token_id})
    env=digest({"python":sys.version,"platform":platform.platform(),"machine":platform.machine(),
                "torch":str(cpu.torch.__version__),"transformers":transformers.__version__,
                "threads":cpu.torch.get_num_threads(),"device":"cpu","dtype":"float32"})
    return env,token_hash

def observed(cpu,adapters,rows,deadline):
    torch=cpu.torch;model=cpu.model;model.eval()
    h=tensor_digest(adapters);records=[];p=experiment()
    with torch.inference_mode():
        for row in rows:
            check_deadline(deadline)
            prefix=cpu.tokenizer.apply_chat_template([{"role":"user","content":row["prompt"]}],tokenize=True,add_generation_prompt=True)
            if not prefix or len(prefix)+p["max_generation_tokens"]>p["max_length"]:raise ValueError("Context bound")
            x=torch.tensor([prefix],dtype=torch.long)
            result=model.generate(input_ids=x,attention_mask=torch.ones_like(x),
                max_new_tokens=p["max_generation_tokens"],do_sample=False,num_beams=1,
                pad_token_id=cpu.tokenizer.eos_token_id)
            output=cpu.tokenizer.decode(result[0,len(prefix):],skip_special_tokens=True).strip()
            if not output:raise RuntimeError("Empty generation; incomplete trial")
            records.append({"id":row["id"],"completed":True,"output":output})
    check_deadline(deadline)
    if tensor_digest(adapters)!=h:raise RuntimeError("Evaluation changed adapter")
    return {"suite_sha256":digest(rows),"adapter_sha256":h,"records":records}

def norm(torch,params):
    values=[p.grad.detach().norm().double() for p in params if p.grad is not None]
    if not values:raise RuntimeError("No gradients")
    return float(torch.stack(values).norm())

def optimize_step(cpu,params,optimizer,arm,entry,encoded):
    torch=cpu.torch;model=cpu.model;model.train()
    for g in optimizer.param_groups:g["lr"]=entry["rate"]
    optimizer.zero_grad(set_to_none=True)
    pad=cpu.tokenizer.pad_token_id
    if pad is None:pad=cpu.tokenizer.eos_token_id
    x,y,m=tensors(torch,encoded[0],pad)
    pos=model(input_ids=x,attention_mask=m,use_cache=False).logits
    indices=[p["index"] for p in entry["pairs"]] if arm=="contrastive" else []
    neg=ny=None
    if indices:
        nx,ny,nm=tensors(torch,encoded[1],pad)
        neg=model(input_ids=nx,attention_mask=nm,use_cache=False).logits
    loss,_=objective(torch,entry["batch"],arm,pos,y,indices=indices,negative_logits=neg,negative_labels=ny)
    with torch.no_grad():
        logp=mean_logprob(torch,pos,y)
        penalties=[]
        if indices:
            other=mean_logprob(torch,neg,ny)
            penalties=[[i,float(torch.nn.functional.softplus(0.2-(logp[i]-other[j])))] for j,i in enumerate(indices)]
        nll=[float(v) for v in -logp]
    loss.backward()
    if any(p.grad is None for p in params):raise RuntimeError("Missing adapter gradient")
    before=float(torch.nn.utils.clip_grad_norm_(params,CLIP_NORM,error_if_nonfinite=True))
    after=norm(torch,params)
    record={"step":entry["step"],"batch_sha256":digest(entry["batch"]),"rate":entry["rate"],
            "positive_nll":nll,"penalties":penalties,"loss":float(loss.detach()),
            "gradient_norm_before":before,"gradient_norm_after":after}
    audit_step(arm,entry,record)
    optimizer.step()
    if any(not bool(p.isfinite().all()) for p in params):raise RuntimeError("Nonfinite adapter")
    optimizer.zero_grad(set_to_none=True)
    return record

def trial(cpu,adapters,frozen,base,baseline,out,arm,encoded,env,tokenizer_hash,deadline,expected_baseline,protocol="legacy",arm_seconds=ARM_SECONDS):
    p=protocol_plan(protocol);torch=cpu.torch;initial=p["initial_adapter_sha256"];start=time.monotonic()
    if type(arm_seconds) is not int or not 1<=arm_seconds<=ARM_SECONDS:raise ValueError("Invalid arm budget")
    deadline=min(deadline,start+arm_seconds)
    out.mkdir()
    restore_snapshot(torch,adapters,baseline,initial)
    torch.manual_seed(SEED)
    params=list(adapters.values())
    def new_optimizer():return torch.optim.AdamW(params,lr=p["entries"][0]["rate"],weight_decay=0.0)
    optimizer=None;gate=RetentionGate(initial,base);steps=[];checks=[]
    def checkpoint(step):
        h=tensor_digest(adapters)
        if tensor_digest(frozen)!=base:raise RuntimeError("Frozen weights changed")
        d=observed(cpu,adapters,evidence()["development"],deadline)
        m=observed(cpu,adapters,probes(),deadline)
        result=gate.observe(step,h,base,d,m)
        event={"step":step,"adapter_sha256":h,"base_sha256":base,"development":d,"methods":m}
        if result["selected"]:
            if snapshot(out/f"checkpoint-{step:03d}.safetensors",adapters)!=h:raise RuntimeError("Checkpoint changed")
        return result,event
    try:
        result,event=checkpoint(0);checks.append(event)
        verify_baseline(event,expected_baseline)
        write(out/"checkpoint-000.json",event)
        check_deadline(deadline)
        optimizer=new_optimizer()
        stop=None;last=None
        for block_start in range(0,STEPS,MICRO_BATCHES):
            if last is not None and time.monotonic()+1.25*last+5>=deadline:
                stop="time_budget";break
            begin=time.monotonic()
            for e,enc in zip(p["entries"][block_start:block_start+MICRO_BATCHES],encoded[block_start:block_start+MICRO_BATCHES]):
                check_deadline(deadline)
                rec=optimize_step(cpu,params,optimizer,arm,e,enc)
                steps.append(rec);write(out/f"step-{e['step']:03d}.json",rec)
            result,event=checkpoint(len(steps))
            if result["restore_required"]:
                restore_snapshot(torch,adapters,out/f"checkpoint-{result['selected_step']:03d}.safetensors",result["retained_adapter_sha256"])
                optimizer=new_optimizer()
                h=tensor_digest(adapters);f=tensor_digest(frozen)
                gate.acknowledge_restore(h,f,not optimizer.state)
                event["restoration"]={"adapter_sha256":h,"base_sha256":f,"optimizer_reset":True}
            checks.append(event);write(out/f"checkpoint-{len(steps):03d}.json",event)
            last=time.monotonic()-begin
            if result["halt"]:stop="retention_patience";break
        if stop is None:stop="pilot_budget"
        final=tensor_digest(adapters);actual_base=tensor_digest(frozen)
        gate.finish(final,actual_base,"patience_or_budget" if stop=="retention_patience" else "authorized_budget")
        if snapshot(out/"adapter.safetensors",adapters)!=final:raise RuntimeError("Final snapshot mismatch")
        check_deadline(deadline)
        report={"arm":arm,"experiment_sha256":digest(p),"initial_adapter_sha256":initial,
                "environment_sha256":env,"tokenizer_sha256":tokenizer_hash,"steps":steps,"checkpoints":checks,
                "stop_reason":stop,"final_adapter_sha256":final,"final_base_sha256":actual_base,
                "elapsed_seconds":time.monotonic()-start}
        write(out/"trial.json",report)
        return report
    finally:
        # Independent next arm always starts from the immutable original.
        if optimizer is not None:optimizer.zero_grad(set_to_none=True)
        restore_snapshot(torch,adapters,baseline,initial)
        cpu.model.eval()

def verify_baseline(checkpoint,expected):
    validate_hash(expected)
    if digest([checkpoint["development"],checkpoint["methods"]])!=expected:
        raise RuntimeError("Baseline differs from preflight; optimization forbidden")

def validate_preflight(report,commitment,expected_digest,protocol="legacy"):
    """Fail closed on missing, mismatched or infeasible real preflight evidence."""
    validate_hash(expected_digest)
    if not isinstance(report,dict) or digest(report)!=expected_digest or report.get("experiment_sha256")!=commitment or report.get("training_performed") is not False:
        raise ValueError("Preflight report identity mismatch")
    p=protocol_plan(protocol)
    if digest(p)!=commitment:raise ValueError("Protocol commitment mismatch")
    if report.get("initial_adapter_sha256")!=p["initial_adapter_sha256"]:
        raise ValueError("Preflight source mismatch")
    for k in ("base_sha256","environment_sha256","tokenizer_sha256","baseline_observations_sha256"):
        validate_hash(report.get(k))
    restore=report.get("perturbation_restore")
    if not isinstance(restore,dict) or restore.get("before_sha256")!=p["initial_adapter_sha256"] or restore.get("restored_sha256")!=p["initial_adapter_sha256"] or restore.get("perturbed_sha256")==p["initial_adapter_sha256"]:
        raise ValueError("Missing perturbation recovery")
    validate_hash(restore.get("perturbed_sha256"))
    info=report.get("tokenizer")
    if not isinstance(info,dict) or info.get("experiment_sha256")!=commitment or info.get("evaluation_checks")!=76:
        raise ValueError("Missing tokenizer evidence")
    seconds=report.get("evaluation_seconds")
    setup=report.get("setup_seconds")
    if any(type(v) not in (int,float) or not math.isfinite(v) or v<=0 for v in (seconds,setup)):
        raise ValueError("Invalid measured timing")
    # Four evaluations are needed for a full arm. This excludes optimization
    # and is only a necessary feasibility screen, not a runtime prediction.
    if 4*seconds>=ARM_SECONDS or setup+2*ARM_SECONDS+15>=TOTAL_SECONDS:
        raise ValueError("Measured timing exceeds proposed budget")
    return report

def allocate_arm_seconds(remaining,evaluation_seconds):
    if not all(type(v) in (float,int) and math.isfinite(v) and v>0 for v in (remaining,evaluation_seconds)):
        raise ValueError("Invalid allocation inputs")
    seconds=min(ARM_SECONDS,math.floor((remaining-30)/2))
    if seconds<2*evaluation_seconds+30:
        raise BudgetExceeded("Insufficient budget for two comparable arms")
    return seconds

def execute(mode,confirmation,commitment,v3_archive,v5_archive,out,allow_download=False,preflight_report=None,preflight_sha256=None,protocol="legacy",runtime_seconds=TOTAL_SECONDS):
    start=time.monotonic()
    if type(runtime_seconds) is not int or not 60<=runtime_seconds<=TOTAL_SECONDS:
        raise ValueError("Invalid runtime budget")
    authorize(mode,confirmation,commitment,protocol)
    prior=None
    if mode=="train":
        if preflight_report is None or preflight_sha256 is None:
            raise ValueError("Separate verified preflight required")
        if protocol=="reinforced":
            from .sapiens_v6_r1_approval import verified_preflight
            prior=verified_preflight(preflight_report,v3_archive,commitment,preflight_sha256)
        else:
            prior=validate_preflight(read(preflight_report),commitment,preflight_sha256)
    p=protocol_plan(protocol);deadline=start+runtime_seconds-15
    out.mkdir(parents=True,exist_ok=False)
    if mode=="train" and protocol=="reinforced":
        from .sapiens_v6_r2_approval import execution_identity
        write(out/"execution-identity.json",execution_identity())
    with watchdog(max(1,deadline-time.monotonic())),tempfile.TemporaryDirectory() as tmp:
        resources=resource_check()
        audit=audit_experiment(v3_archive,v5_archive)
        if mode=="train" and protocol=="reinforced":
            verify_historical_audit(prior["source_audit"],audit,out)
        directory=Path(tmp);previous,hashes=unpack_source(v3_archive,directory)
        from .sapiens_cpu import CPUModel
        cpu=CPUModel(MODEL,REVISION,allow_download)
        cpu.torch.use_deterministic_algorithms(True)
        adapters=restore(cpu,directory/"adapter.safetensors",previous)
        frozen={n:t for n,t in cpu.model.named_parameters() if not t.requires_grad}
        actual={n:t for n,t in cpu.model.named_parameters() if t.requires_grad}
        if set(actual)!=set(adapters) or any(actual[n] is not adapters[n] for n in actual):
            raise RuntimeError("Unexpected trainable tensors")
        if any(t.device.type!="cpu" or t.dtype!=cpu.torch.float32 for t in cpu.model.parameters()):raise RuntimeError("Wrong runtime precision")
        initial=tensor_digest(adapters);base=tensor_digest(frozen)
        if initial!=p["initial_adapter_sha256"] or base!=previous["base_after_sha256"]:raise RuntimeError("Source identity mismatch")
        info,encoded=prepare(cpu.tokenizer,protocol);env,tok=runtime_identity(cpu)
        baseline=out/"baseline.safetensors"
        if snapshot(baseline,adapters)!=initial:raise RuntimeError("Initial snapshot mismatch")
        # No optimizer in preflight. Exercise one real forward pass and a restore.
        first=encoded[0][0][:1];x,y,m=tensors(cpu.torch,first,cpu.tokenizer.eos_token_id)
        with cpu.torch.no_grad():
            loss=cpu.model(input_ids=x,labels=y,attention_mask=m,use_cache=False).loss
        if not math.isfinite(float(loss)) or tensor_digest(adapters)!=initial:raise RuntimeError("Preflight forward failed")
        if tensor_digest(frozen)!=base:raise RuntimeError("Preflight changed frozen base")
        if mode=="preflight":
            recovery=perturbation_restore(cpu.torch,adapters,out/"perturbation-baseline.safetensors")
            if tensor_digest(frozen)!=base:raise RuntimeError("Recovery changed frozen base")
            setup=time.monotonic()-start
            begin=time.monotonic()
            development=observed(cpu,adapters,evidence()["development"],deadline-10)
            methods=observed(cpu,adapters,probes(),deadline-10)
            seconds=time.monotonic()-begin
            gate=RetentionGate(initial,base)
            gate.observe(0,initial,base,development,methods)
            if tensor_digest(frozen)!=base:raise RuntimeError("Evaluation changed frozen base")
            report={"experiment_sha256":commitment,"resources":resources,"source_audit":audit,"source_hashes":hashes,
                "tokenizer":info,"environment_sha256":env,"tokenizer_sha256":tok,"base_sha256":base,
                "initial_adapter_sha256":initial,"forward_loss":float(loss),"perturbation_restore":recovery,
                "setup_seconds":setup,"evaluation_seconds":seconds,"baseline_observations_sha256":digest([development,methods]),
                "training_performed":False}
            write(out/"development.json",development);write(out/"methods.json",methods)
            write(out/"preflight.json",report)
            validate_preflight(report,commitment,digest(report),protocol)
            return
        mismatches=[k for k,v in (("environment_sha256",env),("tokenizer_sha256",tok),("base_sha256",base),("tokenizer",info),("source_hashes",hashes)) if prior[k]!=v]
        if protocol=="reinforced":
            write(out/"runtime-identity-check.json",{"matched":not mismatches,"mismatched_fields":mismatches,
                 "environment_sha256":env,"tokenizer_sha256":tok,"base_sha256":base,"training_performed":False})
        if mismatches:raise RuntimeError("Runtime differs from approved preflight")
        restore_snapshot(cpu.torch,adapters,baseline,initial)
        write(out/"preflight-reference.json",{"preflight_sha256":preflight_sha256,"experiment_sha256":commitment,"training_performed":False})
        # R1 may reduce both arm time ceilings equally to reserve export time.
        if protocol=="reinforced":
            arm_seconds=allocate_arm_seconds(deadline-time.monotonic(),prior["evaluation_seconds"])
        else:
            if deadline-time.monotonic()<2*ARM_SECONDS+10:raise BudgetExceeded("Setup consumed reserved budget")
            arm_seconds=ARM_SECONDS
        write(out/"runtime-budget.json",{"runtime_seconds":runtime_seconds,"arm_seconds":arm_seconds,
             "training_performed":False,"experiment_sha256":commitment})
        trials={}
        try:
            for arm in p["arms"]:
                trials[arm]=trial(cpu,adapters,frozen,base,baseline,out/arm,arm,encoded,env,tok,deadline-10,
                                  prior["baseline_observations_sha256"],protocol,arm_seconds)
            comparison=compare_trials(trials,base,time.monotonic()-start,protocol)
            check_deadline(deadline)
            write(out/"comparison.json",comparison)
        except BaseException as e:
            restore_snapshot(cpu.torch,adapters,baseline,initial)
            write(out/"aborted.json",{"reason":type(e).__name__,"release_ready":False,
                "restored_adapter_sha256":tensor_digest(adapters),"base_sha256":tensor_digest(frozen),
                "completed_arms":list(trials)})
            raise

def run_supervised(args,seconds=TOTAL_SECONDS):
    """Independent parent wall-clock guard; no retry or automatic promotion."""
    if type(seconds) is not int or not 1<=seconds<=TOTAL_SECONDS:
        raise ValueError("Invalid supervisor budget")
    process=multiprocessing.get_context("spawn").Process(target=execute,args=args)
    process.start()
    try:
        process.join(max(0,seconds-5))
        if process.is_alive():
            process.kill()
            process.join(min(5,seconds))
            raise BudgetExceeded("External supervisor killed timed-out worker")
        if process.exitcode!=0:raise RuntimeError("Worker failed; no valid completion")
    finally:
        if process.is_alive():
            process.kill()
            process.join(1)

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mode",choices=("plan","preflight","train"),default="plan")
    parser.add_argument("--confirm");parser.add_argument("--experiment-sha256")
    parser.add_argument("--protocol",choices=("legacy","reinforced"),default="legacy")
    parser.add_argument("--v3-archive",type=Path);parser.add_argument("--v5-archive",type=Path)
    parser.add_argument("--output",type=Path);parser.add_argument("--allow-download",action="store_true")
    parser.add_argument("--preflight-report",type=Path);parser.add_argument("--preflight-sha256")
    parser.add_argument("--runtime-seconds",type=int,default=TOTAL_SECONDS)
    a=parser.parse_args()
    if a.mode=="plan":
        import json
        p=protocol_plan(a.protocol)
        print(json.dumps({"experiment_sha256":digest(p),"plan":p},indent=2));return
    if not all((a.v3_archive,a.v5_archive,a.output)):parser.error("Both archives and fresh output required")
    authorize(a.mode,a.confirm,a.experiment_sha256,a.protocol)
    if a.mode=="train" and not (a.preflight_report and a.preflight_sha256):
        parser.error("Separate verified preflight required")
    if not 60<=a.runtime_seconds<=TOTAL_SECONDS:parser.error("Invalid runtime budget")
    run_supervised((a.mode,a.confirm,a.experiment_sha256,a.v3_archive,a.v5_archive,a.output,
                    a.allow_download,a.preflight_report,a.preflight_sha256,a.protocol,a.runtime_seconds),seconds=a.runtime_seconds)

if __name__=="__main__":main()
