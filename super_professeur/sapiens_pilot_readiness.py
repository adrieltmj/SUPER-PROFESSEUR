"""Preparation VII: operator-local preflight and bounded Qwen rehearsal.

No network access, paid provisioning, full training, or automatic promotion.
Declared approvals are not authenticated by this module. Run only on an already
authorized local machine after an independent review of the actual evidence.
"""
import argparse
from hashlib import sha256
from importlib import metadata
import json
import math
import os
from pathlib import Path
import re
from .genesis_certificates import checksum
from .sapiens_foundation_candidate import candidate
from .sapiens_environment import audit as environment,read_json,GIB
from .sapiens_scientific_curriculum import generate,validate
from .sapiens_sealed_evaluation import validate_sheet
from .sapiens_sft_rehearsal import prepare,attach,optimizer_for,step,checkpoint,restore,partition,tensor_digest

VERSION="sapiens-pilot-readiness-v1"
HEX=re.compile(r"[a-f0-9]{64}")
SCOPE="bounded_local_rehearsal_only"

def hash_ok(v):return isinstance(v,str) and bool(HEX.fullmatch(v))

def installed_inventory():
    packages={}
    for d in metadata.distributions():
        name=d.metadata.get("Name")
        if not name:raise ValueError("Unnamed distribution")
        name=re.sub(r"[-_.]+","-",name.lower())
        if name in packages:raise ValueError("Duplicate installed package: "+name)
        packages[name]=d.version
    return dict(sorted(packages.items()))

def expected_bindings(corpus,model_inventory_sha256,package_sha256,sheet):
    validate_sheet(sheet)
    if not hash_ok(model_inventory_sha256) or not hash_ok(package_sha256):
        raise ValueError("Expected reviewed inventory commitments")
    return {"configuration_sha256":checksum(candidate()),"corpus_manifest_sha256":corpus["sha256"],
            "training_split_sha256":corpus["split_sha256"]["train"],
            "model_inventory_sha256":model_inventory_sha256,"installed_packages_sha256":package_sha256,
            "external_sheet_sha256":checksum(sheet),"external_key_sha256":sheet["key_sha256"]}

def check_declaration(declaration,expected,*,expected_sha256):
    fields={"protocol","scope","bindings","declared_operator","rights_and_provenance_review",
            "independent_suite_custody_review","environment_review","local_compute_authorization"}
    if not isinstance(declaration,dict) or set(declaration)!=fields:
        raise ValueError("Incomplete operator declaration")
    if not hash_ok(expected_sha256) or checksum(declaration)!=expected_sha256:
        raise ValueError("Operator declaration commitment mismatch")
    if declaration["protocol"]!=VERSION or declaration["scope"]!=SCOPE or declaration["bindings"]!=expected:
        raise ValueError("Operator declaration binding mismatch")
    operator=declaration["declared_operator"]
    if not isinstance(operator,str) or not operator.strip() or len(operator)>200:raise ValueError("Declared operator required")
    for field in ("rights_and_provenance_review","independent_suite_custody_review","environment_review","local_compute_authorization"):
        value=declaration[field]
        if not isinstance(value,str) or not value.strip() or len(value)>2000:
            raise ValueError("Explicit review/authorization record required: "+field)
    # Text is evidence supplied by the operator, never proof of independent review.
    return {"declaration_sha256":expected_sha256,"declared_operator":operator,
            "operator_declaration_matches":True,"authorization_authenticated":False,
            "independent_review_verified":False}

def inspect(directory,sheet,*,inventory_sha256=None):
    rows=generate();corpus=validate(rows)
    local=environment(directory,inventory_sha256)
    packages=installed_inventory();package_hash=checksum(packages)
    bindings=expected_bindings(corpus,local["model_inventory"]["sha256"],package_hash,sheet)
    report={"protocol":VERSION,"bindings":bindings,"environment":local,
            "installed_packages":packages,"candidate_rows":corpus["counts"],
            "sheet_questions":len(sheet["questions"]),"sheet_structure_valid":True,
            "external_authorship_verified":False,"training_authorization_verified":False,
            "environment_package_inventory_only":True,
            "technical_pilot_ready":False,"full_training_enabled":False,"automatic_promotion":False}
    report["sha256"]=checksum(report)
    return rows,report

def offline():
    os.environ["HF_HUB_OFFLINE"]="1"
    os.environ["TRANSFORMERS_OFFLINE"]="1"
    os.environ["HF_HUB_DISABLE_TELEMETRY"]="1"
    os.environ["HF_HUB_DISABLE_IMPLICIT_TOKEN"]="1"
    # Must be set before initializing CUDA/cuBLAS in this local CLI process.
    os.environ["CUBLAS_WORKSPACE_CONFIG"]=":4096:8"

def rehearse(directory,sheet,declaration,*,inventory_sha256,declaration_sha256,output):
    if not hash_ok(inventory_sha256):raise ValueError("Reviewed external model inventory digest required")
    rows,report=inspect(directory,sheet,inventory_sha256=inventory_sha256)
    declaration_record=check_declaration(declaration,report["bindings"],expected_sha256=declaration_sha256)
    if not report["environment"]["external_inventory_commitment_matched"] or not all(report["environment"]["host"]["checks"].values()):
        raise ValueError("Local environment preflight failed")
    offline()
    import torch
    from transformers import AutoTokenizer,AutoModelForCausalLM
    if not torch.cuda.is_available() or torch.version.cuda!="12.8" or not torch.cuda.is_bf16_supported():
        raise RuntimeError("Required CUDA 12.8 BF16 device unavailable")
    device=torch.device("cuda:0")
    free,total=torch.cuda.mem_get_info(device)
    if total<22*GIB or free<20*GIB:raise RuntimeError("Insufficient GPU memory for provisional rehearsal")
    # No remote code, network, automatic device placement or unrestricted loader.
    model_path=str(Path(directory).resolve())
    tokenizer=AutoTokenizer.from_pretrained(model_path,local_files_only=True,trust_remote_code=False)
    encoded,token_report=prepare(tokenizer,rows)
    out=Path(output);out.mkdir(parents=True,exist_ok=False)
    torch.cuda.reset_peak_memory_stats(device)
    torch.use_deterministic_algorithms(True)
    torch.backends.cuda.matmul.allow_tf32=False
    model=AutoModelForCausalLM.from_pretrained(model_path,local_files_only=True,
        trust_remote_code=False,use_safetensors=True,torch_dtype=torch.bfloat16,attn_implementation="sdpa")
    model.to(device);model.eval();model.config.use_cache=False
    attach(model);optimizer=optimizer_for(model)
    first=step(model,optimizer,encoded,0)
    saved=checkpoint(model,optimizer,encoded,out/"checkpoint-step-1",1)
    # Two-step trajectory. Restore step one and repeat only the second update
    # to test continuation equivalence; three optimizer calls total.
    reference=step(model,optimizer,encoded,1)
    resumed_optimizer=optimizer_for(model)
    if restore(model,resumed_optimizer,encoded,out/"checkpoint-step-1",expected_sha256=saved["sha256"])!=1:
        raise RuntimeError("Checkpoint step mismatch")
    trainable,frozen=partition(model)
    if tensor_digest(trainable)!=saved["adapter_sha256"] or tensor_digest(frozen)!=saved["base_sha256"]:
        raise RuntimeError("Restored weights differ")
    resumed=step(model,resumed_optimizer,encoded,1)
    restart_equal=(reference["adapter_after_sha256"]==resumed["adapter_after_sha256"]
                   and reference["base_sha256"]==resumed["base_sha256"]
                   and reference["loss"]==resumed["loss"])
    final=checkpoint(model,resumed_optimizer,encoded,out/"checkpoint-step-2",2)
    result={"protocol":VERSION,"bindings":report["bindings"],"declaration":declaration_record,
            "preflight_sha256":report["sha256"],"tokenization":token_report,
            "gpu":{"name":torch.cuda.get_device_name(device),"total_bytes":total,"free_before_bytes":free,
                   "peak_allocated_bytes":torch.cuda.max_memory_allocated(device),
                   "peak_reserved_bytes":torch.cuda.max_memory_reserved(device)},
            "first":first,"reference_second":reference,"resumed_second":resumed,
            "checkpoint_step_1_sha256":saved["sha256"],"checkpoint_step_2_sha256":final["sha256"],
            "optimizer_calls":3,"maximum_steps_per_trajectory":2,"restart_equal":restart_equal,
            "bounded_rehearsal_passed":restart_equal,"real_gradient_rehearsal_performed":True,
            "external_inference_evaluation_performed":False,"independent_validation":False,
            "technical_pilot_ready":False,"full_training_enabled":False,"automatic_promotion":False,
            "limitations":["Local declaration matching does not authenticate authorization or independent review.",
                           "Restart comparison is within the same process, not a cold-machine recovery.",
                           "No sealed model comparison has run; no scientific or neural quality conclusion.",
                           "No full campaign or production adapter export."]}
    result["sha256"]=checksum(result)
    with (out/"rehearsal.json").open("x",encoding="utf-8") as f:json.dump(result,f,indent=2,allow_nan=False)
    return result

def main():
    p=argparse.ArgumentParser(description=__doc__);sub=p.add_subparsers(dest="command",required=True)
    for name in ("inspect","rehearse"):
        s=sub.add_parser(name);s.add_argument("directory",type=Path);s.add_argument("sheet",type=Path)
        s.add_argument("--inventory-sha256",required=name=="rehearse")
        s.add_argument("--output",type=Path,required=True)
        if name=="rehearse":
            s.add_argument("--declaration",type=Path,required=True);s.add_argument("--declaration-sha256",required=True)
            s.add_argument("--confirm-local-rehearsal",action="store_true",required=True)
    args=p.parse_args()
    sheet=read_json(args.sheet,5*1024*1024)
    if args.command=="inspect":
        _,result=inspect(args.directory,sheet,inventory_sha256=args.inventory_sha256)
        with args.output.open("x",encoding="utf-8") as f:json.dump(result,f,indent=2,allow_nan=False)
    else:
        result=rehearse(args.directory,sheet,read_json(args.declaration),inventory_sha256=args.inventory_sha256,
                         declaration_sha256=args.declaration_sha256,output=args.output)
    print(json.dumps(result,indent=2,allow_nan=False))
    return 0 if args.command=="inspect" or result["bounded_rehearsal_passed"] else 1

if __name__=="__main__":raise SystemExit(main())
