"""V7 inference-only diagnostic. No optimizer, backward, training or promotion."""
import argparse
import json
import math
import multiprocessing
import tempfile
import time
from pathlib import Path
from .sapiens_curriculum import digest
from .sapiens_training import MODEL,REVISION,tensor_digest
from .sapiens_v3_runner import resource_check,restore,write
from .sapiens_v4_runner import snapshot,tensors
from .sapiens_v5_runner import unpack_source
from .sapiens_v5_audit import evidence
from .sapiens_v5_qualification import verified_members
from .sapiens_v6_r1_approval import verified_preflight,PLAN_SHA,REPORT_SHA,V3_SHA
from .sapiens_v6_error_audit import audit_experiment,verify_historical_audit,tensor_fingerprints
from .sapiens_v6_runner import prepare,runtime_identity,observed,watchdog,check_deadline
from .sapiens_v6_retention import probes
from .sapiens_v4_selection import grade
from .sapiens_v6_retention import method_scores
from .sapiens_v7_audit import analyze_archive
from .sapiens_v7_exploration import plan
from .sapiens_v7_consolidation import verify_snapshot
from .sapiens_v7_runner import feasible_arm_seconds

DIAGNOSTIC_ENABLED=False
PLAN_COMMITMENT="c8d11c6b018fef1b232870a6f5a109766dbc2126f413a795ff932d308277227d"
MAX_SECONDS=600

def authorize(confirmation,commitment):
    # No activation mechanism in this preparation commit.
    raise PermissionError("V7 inference diagnostic locked; separate session authorization required")

def compare_observations(prior,first,second):
    expected=prior["baseline_observations_sha256"]
    one=digest(first);two=digest(second)
    return {"historical_match":one==expected,"repeat_match":one==two,
            "first_sha256":one,"second_sha256":two,"expected_sha256":expected}

def runtime_check(prior,actual):
    fields=("environment_sha256","tokenizer_sha256","base_sha256","source_hashes","tokenizer")
    mismatches=[k for k in fields if k not in actual or actual[k]!=prior[k]]
    return {"matched":not mismatches,"mismatches":mismatches}

def feasibility(eval_seconds,historical,remaining):
    if type(eval_seconds) not in (int,float) or not math.isfinite(eval_seconds) or eval_seconds<=0:
        raise ValueError("Invalid measured evaluation duration")
    try:
        budget=feasible_arm_seconds(remaining,{"evaluation_seconds":eval_seconds},historical)
    except ValueError:
        return {"passed":False,"arm_seconds":None,"remaining_seconds_assumed":remaining}
    return {"passed":True,"arm_seconds":budget,"remaining_seconds_assumed":remaining}

def execute(confirmation,commitment,v3,v5,diagnostic,r2,out,seconds=MAX_SECONDS,allow_download=False):
    authorize(confirmation,commitment)
    if commitment!=PLAN_COMMITMENT or digest(plan())!=commitment or type(seconds) is not int or not 120<=seconds<=MAX_SECONDS:
        raise ValueError("Invalid diagnostic plan or duration")
    start=time.monotonic();deadline=start+seconds-10
    with watchdog(seconds-10),tempfile.TemporaryDirectory() as tmp:
        prior=verified_preflight(diagnostic,v3,PLAN_SHA,REPORT_SHA)
        historical=analyze_archive(r2,v3,diagnostic)
        out.mkdir(parents=True,exist_ok=False)
        verify_historical_audit(prior["source_audit"],audit_experiment(v3,v5),out)
        resources=resource_check()
        directory=Path(tmp);previous,hashes=unpack_source(v3,directory)
        from .sapiens_cpu import CPUModel
        cpu=CPUModel(MODEL,REVISION,allow_download)
        cpu.torch.use_deterministic_algorithms(True)
        adapters=restore(cpu,directory/"adapter.safetensors",previous)
        frozen={k:v for k,v in cpu.model.named_parameters() if not v.requires_grad}
        actual={k:v for k,v in cpu.model.named_parameters() if v.requires_grad}
        if set(actual)!=set(adapters) or any(actual[k] is not adapters[k] for k in actual):
            raise ValueError("Unexpected adapter layout")
        if any(v.device.type!="cpu" or v.dtype!=cpu.torch.float32 for v in cpu.model.parameters()):
            raise ValueError("Expected CPU FP32")
        initial=tensor_digest(adapters);base=tensor_digest(frozen)
        if initial!=plan()["initial_adapter_sha256"] or base!=prior["base_sha256"]:
            raise ValueError("Source weights mismatch")
        info,encoded=prepare(cpu.tokenizer,"reinforced")
        env,tok=runtime_identity(cpu)
        identity={"environment_sha256":env,"tokenizer_sha256":tok,"base_sha256":base,"source_hashes":hashes,"tokenizer":info}
        match=runtime_check(prior,identity)
        ref=tensor_fingerprints(verified_members(v3,V3_SHA,("adapter.safetensors",))["adapter.safetensors"])
        baseline=out/"baseline.safetensors"
        if snapshot(baseline,adapters)!=initial:raise ValueError("Snapshot mismatch")
        verify_snapshot(baseline,ref,initial)
        # Freeze every parameter: the diagnostic cannot generate parameter gradients.
        for v in cpu.model.parameters():v.requires_grad_(False)
        cpu.model.eval()
        check_deadline(deadline)
        x,y,m=tensors(cpu.torch,encoded[0][0][:1],cpu.tokenizer.eos_token_id)
        with cpu.torch.inference_mode():
            loss=float(cpu.model(input_ids=x,labels=y,attention_mask=m,use_cache=False).loss)
        if not math.isfinite(loss) or loss<0:raise ValueError("Invalid forward loss")
        runs=[];durations=[];scores=[]
        dev=evidence()["development"];methods=probes()
        for i in range(2):
            t=time.monotonic()
            d=observed(cpu,adapters,dev,deadline);m=observed(cpu,adapters,methods,deadline)
            durations.append(time.monotonic()-t)
            _,ds=grade(dev,d,initial,digest(dev));_,ms=method_scores(methods,m,initial)
            runs.append([d,m]);scores.append({"development":ds,"methods":ms})
            write(out/f"observations-{i+1}.json",runs[-1])
        observations=compare_observations(prior,*runs)
        if tensor_digest(adapters)!=initial or tensor_digest(frozen)!=base or any(v.grad is not None for v in cpu.model.parameters()):
            raise RuntimeError("Diagnostic altered model or created gradients")
        verify_snapshot(baseline,ref,initial)
        budget=feasibility(max(durations),historical,1200)
        passed=match["matched"] and observations["historical_match"] and observations["repeat_match"] and budget["passed"]
        report={"plan_sha256":commitment,"resources":resources,"runtime":identity,"runtime_check":match,
                "observations":observations,"scores":scores,"evaluation_seconds":durations,
                "forward_loss":loss,"budget_screen":budget,"adapter_sha256":initial,"base_sha256":base,
                "weights_unchanged":True,"gradients_created":False,"optimizer_steps":0,
                "elapsed_seconds":time.monotonic()-start,"diagnostic_passed":passed,
                "training_performed":False,"training_authorized":False,"release_ready":False}
        check_deadline(deadline);write(out/"diagnostic.json",report)
        if not passed:raise RuntimeError("Diagnostic failed; training remains blocked")

def supervise(args,seconds):
    authorize(args[0],args[1])
    if type(seconds) is not int or not 120<=seconds<=MAX_SECONDS or args[7]!=seconds:raise ValueError("Invalid diagnostic budget")
    p=multiprocessing.get_context("spawn").Process(target=execute,args=args)
    p.start()
    try:
        p.join(seconds-5)
        if p.is_alive():p.kill();p.join(5);raise RuntimeError("Diagnostic timeout")
        if p.exitcode!=0:raise RuntimeError("Diagnostic failed")
    finally:
        if p.is_alive():p.kill();p.join(1)

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--plan",action="store_true",required=True);p.parse_args()
    print(json.dumps({"plan_sha256":PLAN_COMMITMENT,"max_seconds":MAX_SECONDS,
         "evaluation_cases":152,"optimizer_steps":0,"diagnostic_enabled":DIAGNOSTIC_ENABLED,
         "training_authorized":False},indent=2))
