"""Recover V3 evidence and run two inference-only restore cycles.

No optimizer, no training, no new candidate or audit exam. Recompute the
archived paired result and check exact restored outputs twice.
"""
import argparse
import hashlib
import json
from pathlib import Path
import time
from .logos_omega_gpu_compare import compare
from .logos_omega_gpu_diagnostic import MODEL,REVISION,MAX_OUTPUT
from .logos_omega_pretrained_pilot import partitions,prompt,append_record
from .logos_omega_gpu_train import write_json
from .logos_omega_neural import parameter_digest
from .logos_omega_gpu_exam import adapter_manifest

BASE_SHA="5198a3cba1a6b77f4bc25c1a8eb155ce20cf9c73323bfce5870ac4dce39ac06e"
DIAGNOSTIC_SHA="da1f4166cef13e5d3e8e73595846d931dfd1ebf8ef2bfc62113e7e8c6b6f4aea"
RAW_SHA="b7b877ef3c5b7d4daccb36c107b3f8fa6a12dc8bed2e9b2f467fc0052601c500"

def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def records(p):return [json.loads(x) for x in Path(p).read_text().splitlines() if x.strip()]


# Commitments from the independently preserved recovery evidence in Git.
ARCHIVE_SHA256={
    "output/report.json": "3757cc29689e93b8886e746a3fbae5c5e1245928ec1f92d46a65353535e9c906",
    "output/training.json": "1c4c00c9fbc1890d0a8d9d4319d278f4c25acbc83e5aee3775e9d5e446886c44",
    "output/predictions.jsonl": "7c49e04e903e8115a8f4f2c642b0f1cb4e1b0d4da158ab0e53a787f125dd5c87",
    "anchored-preflight.json": "1753239b1b929622c7b8e5759d622a043741cac5cc18a6366556a931f9efe0f5"
}
CHECKPOINT_SHA256={
    "adapter-step-001": "d462a3a62b0b0ce16c0b2b87f60fae5acf4f06cdfbc70d06e276eff920b39a27",
    "adapter-step-012": "fb276a2be9090872b8196a0c7b304c6e8d6b8b8badce16d7460afd3684a23fbc",
    "adapter-step-024": "c0addeafda9bcffcec91b8f89d5ba6209e30e0395191b15a3de5844cd1669e3a",
    "adapter-step-036": "ef541c759171ab67ccaaf7acec0ef5fbfca57a626fd8d61d029359aacf0adfcf",
    "adapter-step-048": "d715c364018e17a2ebddd21a18c77dfa0a78739cb678399bc8e8eca05710b813",
    "adapter-step-060": "70823acff06f31e98fa7e96e0120370cb1483f897966ac8b2be83e165fefa756",
    "adapter-step-072": "bfb25b32e9b6e39608028ff99002ff1d677eaf146fa8606166f2a540bfb4995e",
    "adapter-step-084": "a1c64ddf9d1c7dcf11a3e6e21d6533c8ee2a0164cda122d5d576190a256924a7",
    "adapter-step-096": "63f4cb1095553d0d92aca14b155478de62f59c638e111d2e1d908d124f6dc016",
    "adapter-step-108": "4bf24bb3a8453dd3a019ef23baf2f4ff96adfbb4043d0d0d043d3e31749b2f75",
    "adapter-step-120": "6ef748a93a8ff3a6a8ea1069b60b7c7436d2d9f9758f0330651e5cee6f704616",
    "adapter-step-132": "70484b3dee1ee526ab2028d8c0f2d10c0d8e78c0d6a2e522411f2be45d09d496",
    "adapter-step-144": "81b1b1bc3cedf9b34f20429a2b2b76e24132a963586d41786b1a8193780f97c5"
}
ADAPTER_SHA="55244418a8a5141679151d0c6785d7dae38ab476b769157976a7a5e6cfe6b7e8"

def verify_archive_identity(root):
    root=Path(root)
    for name,expected in ARCHIVE_SHA256.items():
        p=root/name
        if p.is_symlink() or not p.is_file() or sha(p)!=expected:
            raise ValueError("Pinned V3 archive mismatch: "+name)
    for name,expected in CHECKPOINT_SHA256.items():
        adapter_manifest(root/"output"/name,expected)
    return True

def verify_files(root,first):
    root=Path(root);first=Path(first);o=root/"output"
    if (root/"exit_code").read_text().strip()!="0":raise ValueError("V3 did not finish")
    source=first/"recovery"
    if sha(source/"diagnostic-report.json")!=DIAGNOSTIC_SHA or sha(source/"predictions.jsonl")!=RAW_SHA:
        raise ValueError("Original diagnostic evidence mismatch")
    verify_archive_identity(root)
    pre=json.loads((root/"anchored-preflight.json").read_text())
    t=json.loads((o/"training.json").read_text())
    r=json.loads((o/"report.json").read_text())
    if pre["recipe"]!="anchored-v3" or pre["examples"]!=144 or pre["reference_completion_tolerant_correct"]!=144:
        raise ValueError("V3 curriculum mismatch")
    if t["steps"]!=144 or t["base_before"]!=BASE_SHA or t["base_after"]!=BASE_SHA or t["adapter_before"]==t["adapter_after"] or t["adapter_after"]!=ADAPTER_SHA:
        raise ValueError("V3 training integrity mismatch")
    if r["recipe"]!="anchored-v3" or r["curriculum_sha256"]!=pre["curriculum_sha256"] or not r["adapter_identity_verified"] or not r["training_performed"] or r["adapter_sha256"]!=t["adapter_after"] or t["checkpoint"]!=r["checkpoint"] or r["checkpoint"]!="adapter-step-144":
        raise ValueError("V3 report identity mismatch")
    prior=records(source/"predictions.jsonl")
    baseline=json.loads((source/"diagnostic-report.json").read_text())
    archived=records(o/"predictions.jsonl")
    rescored=compare(prior,baseline,archived)
    for k in ("partition_sha256","metrics","checks","eligible_for_manual_review"):
        if r[k]!=rescored[k]:raise ValueError("Archived comparison mismatch: "+k)
    manifests={}
    for step in [1]+list(range(12,145,12)):
        p=o/f"adapter-step-{step:03d}";m=json.loads((p/"manifest.json").read_text())
        if not {"adapter_model.safetensors","adapter_config.json"}<=set(m) or not set(m)<={"adapter_model.safetensors","adapter_config.json","README.md"}:
            raise ValueError("Invalid checkpoint manifest")
        for name,h in m.items():
            if (p/name).is_symlink() or sha(p/name)!=h:raise ValueError("Checkpoint file hash mismatch")
        manifests[p.name]=sha(p/"manifest.json")
    if json.loads((o/r["checkpoint"]/"manifest.json").read_text())!=t["adapter_files"]:
        raise ValueError("Final checkpoint differs from training report")
    return {"report_sha256":sha(o/"report.json"),"training_sha256":sha(o/"training.json"),
            "predictions_sha256":sha(o/"predictions.jsonl"),"preflight_sha256":sha(root/"anchored-preflight.json"),
            "adapter_parameter_sha256":t["adapter_after"],"base_parameter_sha256":BASE_SHA,
            "checkpoint_manifest_sha256":manifests,"rescored":rescored,"checkpoint":r["checkpoint"]}


def backup_members(root,first):
    """Only pinned historical evidence and adapter files; never cache or secrets."""
    root=Path(root);first=Path(first)
    entries={"v3/exit_code":root/"exit_code",
             "first/recovery/diagnostic-report.json":first/"recovery/diagnostic-report.json",
             "first/recovery/predictions.jsonl":first/"recovery/predictions.jsonl"}
    entries.update({"v3/"+name:root/name for name in ARCHIVE_SHA256})
    for name,expected in CHECKPOINT_SHA256.items():
        p=root/"output"/name
        manifest=adapter_manifest(p,expected)
        for filename in ["manifest.json",*sorted(manifest)]:
            entries[f"v3/output/{name}/{filename}"]=p/filename
    return entries

def verify_backup(path):
    """Extract only bounded, regular allowlisted members to a temporary directory."""
    import tempfile
    import zipfile
    import stat
    with tempfile.TemporaryDirectory() as tmp, zipfile.ZipFile(path) as z:
        root=Path(tmp)
        names=set()
        allowed={"v3/exit_code","first/recovery/diagnostic-report.json",
                 "first/recovery/predictions.jsonl",*("v3/"+n for n in ARCHIVE_SHA256)}
        for n in CHECKPOINT_SHA256:
            allowed.update(f"v3/output/{n}/{f}" for f in
                           ("manifest.json","adapter_config.json","adapter_model.safetensors","README.md"))
        total=0
        for item in z.infolist():
            name=item.filename
            if (name not in allowed or name in names or item.is_dir()
                or stat.S_ISLNK(item.external_attr>>16) or not 0<item.file_size<=64*1024**2):
                raise ValueError("Unexpected backup member")
            names.add(name);total+=item.file_size
            if total>1024*1024**2:raise ValueError("Backup size limit")
            p=root/name;p.parent.mkdir(parents=True,exist_ok=True)
            with z.open(item) as src,p.open("xb") as dst:
                import shutil
                shutil.copyfileobj(src,dst)
        expected=set(backup_members(root/"v3",root/"first"))
        if names!=expected:raise ValueError("Incomplete or unexpected backup inventory")
        evidence=verify_files(root/"v3",root/"first")
    return {"archive_sha256":sha(path),"bytes":Path(path).stat().st_size,
            "members":len(names),"evidence":evidence,"base_model":MODEL,
            "base_revision":REVISION,"base_parameter_sha256":BASE_SHA,
            "base_weights_included":False,"training_performed":False,
            "file_verification_passed":True,"external_storage_verified":False,
            "gpu_restoration_performed":False}

def export_backup(root,first,out):
    """Create a verified ZIP, without uploading, loading weights or training."""
    import zipfile
    import os
    verify_files(root,first)
    entries=backup_members(root,first)
    out=Path(out);tmp=out.with_name(out.name+".partial")
    if out.exists() or out.is_symlink():raise FileExistsError(out)
    for p in entries.values():
        if p.is_symlink() or not p.is_file() or not 0<p.stat().st_size<=64*1024**2:
            raise ValueError("Invalid source file")
    if sum(p.stat().st_size for p in entries.values())>1024*1024**2:
        raise ValueError("Backup size limit")
    with tmp.open("xb") as raw:
        try:
            with zipfile.ZipFile(raw,"w",compression=zipfile.ZIP_DEFLATED,compresslevel=1) as z:
                for name,p in sorted(entries.items()):z.write(p,name)
            raw.flush();os.fsync(raw.fileno())
            result=verify_backup(tmp)
            os.link(tmp,out)
        finally:
            tmp.unlink()
    fd=os.open(out.parent,os.O_RDONLY)
    try:os.fsync(fd)
    finally:os.close(fd)
    return result

def run(root,first,out,*,confirm=False):
    if not confirm:raise ValueError("Explicit recovery authorization required")
    start=time.monotonic();root=Path(root);out=Path(out)
    evidence=verify_files(root,first);out.mkdir(parents=True,exist_ok=False)
    write_json(out/"evidence.json",evidence)
    import torch
    from transformers import AutoModelForCausalLM,AutoTokenizer
    from peft import PeftModel
    from peft.utils import get_peft_model_state_dict
    if not torch.cuda.is_available() or torch.cuda.device_count()!=1 or not torch.cuda.is_bf16_supported():
        raise RuntimeError("Dedicated BF16 GPU required")
    opts={"revision":REVISION,"local_files_only":True,"trust_remote_code":False,"token":False}
    tokenizer=AutoTokenizer.from_pretrained(MODEL,**opts)
    base=AutoModelForCausalLM.from_pretrained(MODEL,torch_dtype=torch.bfloat16,device_map={"":"cuda:0"},use_safetensors=True,**opts).eval()
    saved=records(root/"output/predictions.jsonl")
    def signature(rows):
        return [(r["partition"],r["id"],r["raw"],r["generated_tokens"],r["hit_token_cap"]) for r in rows]
    cycles=[]
    for cycle in (1,2):
        model=PeftModel.from_pretrained(base,root/"output"/evidence["checkpoint"],is_trainable=False,local_files_only=True).eval()
        frozen={n:p for n,p in model.named_parameters() if "lora_" not in n}
        if parameter_digest(frozen)!=BASE_SHA or parameter_digest(get_peft_model_state_dict(model))!=evidence["adapter_parameter_sha256"] or any(p.requires_grad for p in model.parameters()):
            raise RuntimeError("Restored weight identity mismatch")
        model.config.use_cache=True;rows=[]
        with torch.inference_mode():
            for part,items in partitions().items():
                for q in items:
                    msg=tokenizer.apply_chat_template([{"role":"user","content":prompt(q)}],tokenize=False,add_generation_prompt=True)
                    encoded=tokenizer(msg,return_tensors="pt",add_special_tokens=False).to("cuda:0")
                    n=encoded["input_ids"].shape[-1]
                    if n>1024:raise ValueError("Input limit")
                    tokens=model.generate(**encoded,max_new_tokens=MAX_OUTPUT,do_sample=False,pad_token_id=tokenizer.eos_token_id)[0,n:]
                    r={"partition":part,"id":q["id"],"raw":tokenizer.decode(tokens,skip_special_tokens=True).strip(),"generated_tokens":int(tokens.numel()),"hit_token_cap":int(tokens.numel())>=MAX_OUTPUT}
                    append_record(out/f"cycle-{cycle}.jsonl",r);rows.append(r)
        cycles.append({"cycle":cycle,"cases":len(rows),"exact_output_match":signature(rows)==signature(saved),"matches":sum(a==b for a,b in zip(signature(rows),signature(saved))),"sha256":sha(out/f"cycle-{cycle}.jsonl")})
        if parameter_digest(frozen)!=BASE_SHA or parameter_digest(get_peft_model_state_dict(model))!=evidence["adapter_parameter_sha256"]:
            raise RuntimeError("Weights changed in recovery")
        del frozen
        base=model.unload()
        del model
    result={"evidence":evidence,"cycles":cycles,"restoration_passed":all(c["exact_output_match"] for c in cycles),
            "training_performed":False,"independent_exam_performed":False,"automatic_promotion":False,"seconds":time.monotonic()-start}
    write_json(out/"report.json",result)
    return result

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--v3",type=Path);p.add_argument("--first",type=Path)
    p.add_argument("--output",type=Path)
    mode=p.add_mutually_exclusive_group(required=True)
    mode.add_argument("--confirm-recovery",action="store_true")
    mode.add_argument("--export-backup",action="store_true")
    mode.add_argument("--verify-backup",type=Path)
    a=p.parse_args()
    if a.verify_backup:
        if any((a.v3,a.first,a.output)):p.error("Only --verify-backup is required")
        result=verify_backup(a.verify_backup)
    else:
        if not all((a.v3,a.first,a.output)):p.error("--v3, --first and --output are required")
        result=export_backup(a.v3,a.first,a.output) if a.export_backup else run(a.v3,a.first,a.output,confirm=a.confirm_recovery)
    print(json.dumps(result,indent=2))
