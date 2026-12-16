"""V7 stage 08: isolated matched-policy runner, inactive pending authorization.
The separate progressive curriculum is not executed by this pilot.
"""
import argparse
import json
import math
import multiprocessing
import time
import tempfile
from pathlib import Path
from .sapiens_curriculum import digest
from .sapiens_independent import validate_hash
from .sapiens_training import MODEL,REVISION,SEED,tensor_digest
from .sapiens_v3_runner import resource_check,restore,write
from .sapiens_v4_runner import snapshot,restore_snapshot
from .sapiens_v5_runner import unpack_source
from .sapiens_v5_audit import evidence
from .sapiens_v6_retention import probes
from .sapiens_v6_runner import (prepare,runtime_identity,observed,optimize_step,verify_baseline,
    watchdog,check_deadline,allocate_arm_seconds)
from .sapiens_v6_experiment import audit_step
from .sapiens_v6_error_audit import audit_experiment,verify_historical_audit,tensor_fingerprints
from .sapiens_v6_r1_approval import verified_preflight,PLAN_SHA,REPORT_SHA,V3_SHA
from .sapiens_v5_qualification import verified_members
from .sapiens_v7_exploration import ExplorationGate,plan,POLICIES
from .sapiens_v7_gradients import measure_delta,validate_update_evidence
from .sapiens_v7_consolidation import verify_snapshot
from .sapiens_v7_audit import analyze_archive

from .sapiens_v7_approval import authorize,TRAINING_ENABLED

def check_update(entry,record,expected_before,generation,optimizer_step):
    audit_step("supervised",entry,record["optimization"])
    validate_hash(record["before_sha256"]);validate_hash(record["after_sha256"])
    if record["before_sha256"]!=expected_before or record["after_sha256"]==expected_before:
        raise ValueError("Update chain mismatch or unchanged parameters")
    if type(record["optimizer_generation"]) is not int or record["optimizer_generation"]!=generation or type(record["optimizer_step"]) is not int or record["optimizer_step"]!=optimizer_step:
        raise ValueError("Optimizer continuity mismatch")
    t=record["telemetry"];o=record["optimization"]
    if any(t[k]!=o[k] for k in ("gradient_norm_before","gradient_norm_after")):
        raise ValueError("Gradient telemetry mismatch")
    if record["relative_update_norm"]!=validate_update_evidence(t)["relative_update_norm"]:
        raise ValueError("Update magnitude mismatch")
    return record["after_sha256"]

def optimizer_counter(optimizer,params):
    if set(optimizer.state)!=set(params):raise ValueError("Incomplete optimizer state")
    values=[]
    for p in params:
        s=optimizer.state[p]
        for k in ("exp_avg","exp_avg_sq"):
            if s[k].shape!=p.shape or not bool(s[k].isfinite().all()):raise ValueError("Invalid optimizer moments")
        v=float(s["step"])
        if not math.isfinite(v) or v<1 or not v.is_integer():raise ValueError("Invalid optimizer counter")
        values.append(int(v))
    if len(set(values))!=1:raise ValueError("Divergent optimizer counters")
    return values[0]

def trial(cpu,adapters,frozen,base,baseline,folder,policy,encoded,prior,reference,deadline,*,confirmation=None,commitment=None):
    authorize(confirmation,commitment)
    if policy not in POLICIES or len(encoded)!=24 or any(len(enc[0])!=4 for enc in encoded):
        raise ValueError("Incomplete or invalid matched exposure")
    p=plan();torch=cpu.torch;initial=p["initial_adapter_sha256"]
    start=time.monotonic()
    folder.mkdir();restore_snapshot(torch,adapters,baseline,initial)
    torch.manual_seed(SEED)
    params=list(adapters.values());gate=ExplorationGate(policy,initial,base)
    optimizer=None;generation=0;counter=0;active=initial;steps=[];checks=[]
    def create_optimizer():return torch.optim.AdamW(params,lr=p["entries"][0]["rate"],weight_decay=0.0)
    def checkpoint(step):
        nonlocal optimizer,generation,counter,active
        check_deadline(deadline)
        if tensor_digest(frozen)!=base or tensor_digest(adapters)!=active:raise RuntimeError("Checkpoint state mismatch")
        d=observed(cpu,adapters,evidence()["development"],deadline)
        m=observed(cpu,adapters,probes(),deadline)
        if tensor_digest(frozen)!=base:raise RuntimeError("Evaluation changed base")
        event=gate.observe(step,active,base,d,m)
        if step==0:verify_baseline({"development":d,"methods":m},prior["baseline_observations_sha256"])
        path=folder/f"checkpoint-{step:03d}.safetensors"
        if snapshot(path,adapters)!=active:raise RuntimeError("Snapshot mismatch")
        verify_snapshot(path,reference,active)
        if event["restore_required"]:
            restore_snapshot(torch,adapters,folder/f"checkpoint-{event['selected_step']:03d}.safetensors",event["selected_adapter_sha256"])
            optimizer=create_optimizer();generation+=1;counter=0
            active=tensor_digest(adapters)
            gate.acknowledge_restore(active,tensor_digest(frozen),not optimizer.state)
        event=gate.history[-1]
        record={"step":step,"development":d,"methods":m,"decision":event,"post_checkpoint_sha256":active,
                "optimizer_generation":generation,"optimizer_step":counter}
        checks.append(record);write(folder/f"checkpoint-{step:03d}.json",record)
    try:
        checkpoint(0);optimizer=create_optimizer()
        for entry,enc in zip(p["entries"],encoded):
            check_deadline(deadline)
            if tensor_digest(adapters)!=active:raise RuntimeError("Unexpected adapter state")
            previous={k:v.detach().cpu().clone() for k,v in adapters.items()}
            rec=optimize_step(cpu,params,optimizer,"supervised",entry,enc)
            telemetry=measure_delta(torch,previous,adapters)
            telemetry.update({k:rec[k] for k in ("gradient_norm_before","gradient_norm_after")})
            after=tensor_digest(adapters);counter+=1
            item={"optimization":rec,"telemetry":telemetry,
                  "relative_update_norm":validate_update_evidence(telemetry)["relative_update_norm"],
                  "before_sha256":active,"after_sha256":after,
                  "optimizer_generation":generation,"optimizer_step":optimizer_counter(optimizer,params)}
            active=check_update(entry,item,active,generation,counter)
            steps.append(item);write(folder/f"step-{entry['step']:03d}.json",item)
            if entry["step"]%8==0:checkpoint(entry["step"])
        result=gate.finish(active,tensor_digest(frozen))
        if snapshot(folder/"adapter.safetensors",adapters)!=active:raise RuntimeError("Final snapshot mismatch")
        verify_snapshot(folder/"adapter.safetensors",reference,active)
        report={"policy":policy,"plan_sha256":digest(p),"steps":steps,"checkpoints":checks,
                "result":result,"final_adapter_sha256":active,"base_sha256":base,"elapsed_seconds":time.monotonic()-start}
        check_deadline(deadline);write(folder/"trial.json",report)
        return report
    finally:
        if optimizer is not None:optimizer.zero_grad(set_to_none=True)
        restore_snapshot(torch,adapters,baseline,initial);cpu.model.eval()

def replay(folder,report,prior,reference):
    p=plan();initial=p["initial_adapter_sha256"];base=prior["base_sha256"]
    if report["plan_sha256"]!=digest(p) or report["base_sha256"]!=base or len(report["steps"])!=24 or len(report["checkpoints"])!=4:
        raise ValueError("Incomplete trial")
    gate=ExplorationGate(report["policy"],initial,base);active=initial;generation=0;counter=0
    for index,ck in enumerate(report["checkpoints"]):
        step=index*8
        if ck["step"]!=step:raise ValueError("Wrong checkpoint sequence")
        if index:
            for entry,rec in zip(p["entries"][step-8:step],report["steps"][step-8:step]):
                active=check_update(entry,rec,active,generation,counter+1);counter+=1
        verify_snapshot(folder/f"checkpoint-{step:03d}.safetensors",reference,active)
        if index==0:verify_baseline(ck,prior["baseline_observations_sha256"])
        decision=gate.observe(step,active,base,ck["development"],ck["methods"])
        if decision["restore_required"]:
            active=decision["selected_adapter_sha256"]
            verify_snapshot(folder/f"checkpoint-{decision['selected_step']:03d}.safetensors",reference,active)
            gate.acknowledge_restore(active,base,True);generation+=1;counter=0
        if ck["decision"]!=gate.history[-1] or ck["post_checkpoint_sha256"]!=active or ck["optimizer_generation"]!=generation or ck["optimizer_step"]!=counter:
            raise ValueError("Checkpoint replay mismatch")
    result=gate.finish(active,base)
    if report["result"]!=result or report["final_adapter_sha256"]!=active:raise ValueError("Final selection mismatch")
    verify_snapshot(folder/"adapter.safetensors",reference,active)
    return {"policy":report["policy"],"updates":24,"selected":result["selected"],
            "release_ready":False,"automatic_promotion":False}

def assert_matched_prefix(reports):
    """Both arms are identical until the first checkpoint decision."""
    if set(reports)!=set(POLICIES):raise ValueError("Missing policy")
    a,b=(reports[k] for k in POLICIES)
    if len(a["steps"])!=24 or len(b["steps"])!=24 or len(a["checkpoints"])!=4 or len(b["checkpoints"])!=4:
        raise ValueError("Incomplete exposure")
    if a["steps"][:8]!=b["steps"][:8]:raise ValueError("First block diverged before policy decision")
    for x,y in zip(a["checkpoints"][:2],b["checkpoints"][:2]):
        for k in ("step","development","methods"):
            if x[k]!=y[k]:raise ValueError("Pre-policy observations differ")
        for k in ("adapter_sha256","base_sha256","observations_sha256"):
            if x["decision"][k]!=y["decision"][k]:raise ValueError("Pre-policy tensor identity differs")
    return True

def feasible_arm_seconds(remaining,prior,historical):
    """Necessary budget screen from observed historical times, not a guarantee."""
    budget=allocate_arm_seconds(remaining,prior["evaluation_seconds"])
    previous=max(r["elapsed_seconds"] for r in historical["arms"].values())
    if budget<max(4*prior["evaluation_seconds"]+30,1.25*previous):
        raise ValueError("Insufficient time for full matched arms")
    return budget

def execute(confirmation,commitment,v3,v5,diagnostic,r2,out,runtime_seconds=1380,allow_download=False):
    identity=authorize(confirmation,commitment)
    if commitment!=digest(plan()) or type(runtime_seconds) is not int or not 360<=runtime_seconds<=1380:
        raise ValueError("Invalid plan or budget")
    start=time.monotonic();deadline=start+runtime_seconds-15
    with watchdog(runtime_seconds-15),tempfile.TemporaryDirectory() as tmp:
        prior=verified_preflight(diagnostic,v3,PLAN_SHA,REPORT_SHA)
        audit=analyze_archive(r2,v3,diagnostic)
        out.mkdir(parents=True,exist_ok=False);write(out/"historical-r2.json",audit)
        write(out/"execution-identity.json",identity)
        verify_historical_audit(prior["source_audit"],audit_experiment(v3,v5),out)
        resource_check()
        directory=Path(tmp);previous,hashes=unpack_source(v3,directory)
        from .sapiens_cpu import CPUModel
        cpu=CPUModel(MODEL,REVISION,allow_download);cpu.torch.use_deterministic_algorithms(True)
        adapters=restore(cpu,directory/"adapter.safetensors",previous)
        frozen={n:p for n,p in cpu.model.named_parameters() if not p.requires_grad}
        actual={n:p for n,p in cpu.model.named_parameters() if p.requires_grad}
        if set(actual)!=set(adapters) or any(actual[n] is not adapters[n] for n in actual):
            raise RuntimeError("Trainable parameter mismatch")
        if any(p.device.type!="cpu" or p.dtype!=cpu.torch.float32 for p in cpu.model.parameters()):
            raise RuntimeError("Wrong precision or device")
        initial=tensor_digest(adapters);base=tensor_digest(frozen);info,encoded=prepare(cpu.tokenizer,"reinforced");env,tok=runtime_identity(cpu)
        if initial!=plan()["initial_adapter_sha256"] or any(prior[k]!=v for k,v in (("base_sha256",base),("source_hashes",hashes),("tokenizer",info),("environment_sha256",env),("tokenizer_sha256",tok))):
            raise RuntimeError("Approved source or runtime mismatch")
        write(out/"runtime-identity-check.json",{"environment_sha256":env,"tokenizer_sha256":tok,"base_sha256":base,"source_hashes":hashes,"tokenizer":info,"matched":True})
        reference=tensor_fingerprints(verified_members(v3,V3_SHA,("adapter.safetensors",))["adapter.safetensors"])
        baseline=out/"baseline.safetensors";snapshot(baseline,adapters);verify_snapshot(baseline,reference,initial)
        budget=feasible_arm_seconds(deadline-time.monotonic(),prior,audit)
        write(out/"runtime-budget.json",{"runtime_seconds":runtime_seconds,"arm_seconds":budget,"plan_sha256":commitment})
        results={};reports={}
        try:
            for policy in POLICIES:
                folder=out/policy
                begin=time.monotonic()
                report=trial(cpu,adapters,frozen,base,baseline,folder,policy,encoded,prior,reference,min(deadline-10,begin+budget),confirmation=confirmation,commitment=commitment)
                elapsed=time.monotonic()-begin
                if elapsed>budget:raise RuntimeError("Arm budget exceeded")
                reports[policy]=report
                results[policy]={**replay(folder,report,prior,reference),"elapsed_seconds":elapsed}
            assert_matched_prefix(reports)
            check_deadline(deadline)
            write(out/"comparison.json",{"arms":results,"matched_exposure":True,"matched_first_block":True,"total_updates":48,
                  "elapsed_seconds":time.monotonic()-start,"causal_superiority_verified":False,
                  "automatic_promotion":False,"release_ready":False})
        except BaseException:
            restore_snapshot(cpu.torch,adapters,baseline,initial)
            write(out/"aborted.json",{"restored_sha256":tensor_digest(adapters),"release_ready":False})
            raise

def supervise(args,seconds):
    # Authorization checked in parent and worker; no retry.
    authorize(args[0],args[1])
    if type(seconds) is not int or not 360<=seconds<=1380 or args[7]!=seconds:raise ValueError("Invalid supervisor budget")
    process=multiprocessing.get_context("spawn").Process(target=execute,args=args)
    process.start()
    try:
        process.join(seconds-5)
        if process.is_alive():
            process.kill();process.join(5)
            raise RuntimeError("V7 supervisor timeout")
        if process.exitcode!=0:raise RuntimeError("V7 worker failed")
    finally:
        if process.is_alive():process.kill();process.join(1)

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mode",choices=("plan","train"),default="plan")
    parser.add_argument("--confirm");parser.add_argument("--commitment")
    for k in ("v3","v5","diagnostic","r2","output"):parser.add_argument("--"+k,type=Path)
    parser.add_argument("--runtime-seconds",type=int,default=1380)
    parser.add_argument("--allow-download",action="store_true")
    a=parser.parse_args()
    if a.mode=="plan":
        print(json.dumps({"plan":plan(),"sha256":digest(plan()),"training_enabled":TRAINING_ENABLED},indent=2));return
    authorize(a.confirm,a.commitment)
    if not all((a.v3,a.v5,a.diagnostic,a.r2,a.output)):parser.error("Pinned archives and fresh output required")
    supervise((a.confirm,a.commitment,a.v3,a.v5,a.diagnostic,a.r2,a.output,a.runtime_seconds,a.allow_download),a.runtime_seconds)

if __name__=="__main__":main()
