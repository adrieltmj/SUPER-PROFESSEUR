"""V3 AdamW continuation checkpoints. Safe tensor storage, no pickle.

Resume requires a separately trusted manifest digest and the same runtime,
device, frozen base, corpus and training configuration. No bitwise guarantee
across hardware or nondeterministic kernels.
"""
import hashlib
import json
import math
import os
import re
from pathlib import Path

from .sapiens_training import MODEL, REVISION, RANK, ALPHA, SEED, BATCH

MAX_BYTES=32*1024**2
MAX_MANIFEST=128*1024


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def read_bounded(path, limit):
    if path.is_symlink() or not path.is_file():
        raise ValueError("Missing or linked checkpoint file")
    with path.open("rb") as stream:
        data=stream.read(limit+1)
    if not data or len(data)>limit:
        raise ValueError("Checkpoint size out of bounds")
    return data


def runtime(torch,device):
    return {"torch":str(torch.__version__),"device":device,
            "cuda":str(torch.version.cuda) if device=="cuda:0" else None,
            "gpu":torch.cuda.get_device_name(0) if device=="cuda:0" else None,
            "threads":torch.get_num_threads(),
            "deterministic":torch.are_deterministic_algorithms_enabled(),
            "cpu_threads_interop":torch.get_num_interop_threads()}


def configuration(torch,device,corpus,base,planned):
    from .sapiens_contrastive_v3 import LR,MARGIN,CONTRAST_WEIGHT
    return {"model":MODEL,"revision":REVISION,"rank":RANK,"alpha":ALPHA,
            "seed":SEED,"batch":BATCH,"lr":LR,"margin":MARGIN,
            "contrast_weight":CONTRAST_WEIGHT,"corpus_sha256":corpus,
            "base_sha256":base,"planned_steps":planned,"optimizer":"AdamW-default-v1",
            "runtime":runtime(torch,device)}


def validate_history(history,step,planned):
    if type(step) is not int or not 1<=step<=planned or not isinstance(history,list) or len(history)!=step:
        raise ValueError("Invalid checkpoint step/history")
    for item in history:
        if not isinstance(item,dict) or set(item)!={"loss","sft","contrast"}:
            raise ValueError("Invalid loss history")
        if any(type(v) not in (int,float) or not math.isfinite(v) or v<0 for v in item.values()):
            raise ValueError("Nonfinite or negative loss")


def save(directory,torch,adapters,optimizer,history,config,initial_sha):
    from safetensors.torch import save_file
    step=len(history)
    validate_history(history,step,config["planned_steps"])
    if not re.fullmatch(r"[0-9a-f]{64}",initial_sha):
        raise ValueError("Invalid initial adapter digest")
    target=Path(directory)/f"resume-{step:04d}"
    if target.exists() or target.is_symlink():
        raise ValueError("Resume checkpoint already exists")
    tmp=target.with_name(target.name+".partial")
    tmp.mkdir(exist_ok=False)
    tensors={}
    for name,param in adapters.items():
        tensors["weight:"+name]=param.detach().cpu().contiguous()
        state=optimizer.state[param]
        if set(state)!={"step","exp_avg","exp_avg_sq"}:
            raise ValueError("Unexpected AdamW state")
        for key,value in state.items():
            if not torch.is_tensor(value):
                raise ValueError("Unexpected AdamW state type")
            tensors[key+":"+name]=value.detach().cpu().contiguous()
    tensors["rng:cpu"]=torch.get_rng_state()
    if config["runtime"]["device"]=="cuda:0":
        tensors["rng:cuda"]=torch.cuda.get_rng_state(0).cpu()
    file=tmp/"state.safetensors"
    save_file(tensors,str(file))
    raw=read_bounded(file,MAX_BYTES)
    with file.open("rb") as stream:os.fsync(stream.fileno())
    manifest={"format":"sapiens-v3-resume-1","configuration":config,"step":step,
              "history":history,"initial_adapter_sha256":initial_sha,"state_sha256":digest(raw)}
    data=json.dumps(manifest,sort_keys=True,separators=(",",":"),allow_nan=False).encode()
    if len(data)>MAX_MANIFEST:raise ValueError("Resume manifest too large")
    with (tmp/"manifest.json").open("xb") as stream:
        stream.write(data);stream.flush();os.fsync(stream.fileno())
    os.replace(tmp,target)
    return {"path":str(target),"step":step,"manifest_sha256":digest(data)}


def restore(directory,pin,torch,adapters,optimizer,config):
    from safetensors.torch import load
    directory=Path(directory)
    if directory.is_symlink() or not directory.is_dir() or not re.fullmatch(r"resume-[0-9]{4}",directory.name):
        raise ValueError("Expected committed resume directory")
    if not isinstance(pin,str) or not re.fullmatch(r"[0-9a-f]{64}",pin):
        raise ValueError("Trusted manifest SHA-256 required")
    raw=read_bounded(directory/"manifest.json",MAX_MANIFEST)
    if digest(raw)!=pin:raise ValueError("Resume manifest digest mismatch")
    m=json.loads(raw)
    if not isinstance(m,dict) or set(m)!={"format","configuration","step","history","initial_adapter_sha256","state_sha256"}:
        raise ValueError("Unexpected resume manifest")
    if m["format"]!="sapiens-v3-resume-1" or m["configuration"]!=config:
        raise ValueError("Runtime or training configuration mismatch")
    step=m["step"]
    validate_history(m["history"],step,config["planned_steps"])
    if directory.name!=f"resume-{step:04d}" or not re.fullmatch(r"[0-9a-f]{64}",m["initial_adapter_sha256"]):
        raise ValueError("Resume step or initial digest mismatch")
    data=read_bounded(directory/"state.safetensors",MAX_BYTES)
    if digest(data)!=m["state_sha256"]:raise ValueError("Resume tensor digest mismatch")
    loaded=load(data)
    cuda=config["runtime"]["device"]=="cuda:0"
    keys={kind+":"+name for name in adapters for kind in ("weight","step","exp_avg","exp_avg_sq")}
    keys.add("rng:cpu")
    if cuda:keys.add("rng:cuda")
    if set(loaded)!=keys:raise ValueError("Resume tensor names mismatch")
    for name,param in adapters.items():
        for kind in ("weight","exp_avg","exp_avg_sq"):
            t=loaded[kind+":"+name]
            if t.shape!=param.shape or t.dtype!=param.dtype or not torch.isfinite(t).all().item():
                raise ValueError("Invalid resume tensor")
            if kind=="exp_avg_sq" and (t<0).any().item():
                raise ValueError("Negative second moment")
        t=loaded["step:"+name]
        if t.ndim!=0 or t.dtype not in (torch.float32,torch.float64) or t.item()!=step:
            raise ValueError("Invalid optimizer step")
    for key in ("rng:cpu","rng:cuda") if cuda else ("rng:cpu",):
        t=loaded[key]
        current=torch.cuda.get_rng_state(0) if key=="rng:cuda" else torch.get_rng_state()
        if t.dtype!=torch.uint8 or t.shape!=current.shape:
            raise ValueError("Invalid RNG state")
    with torch.no_grad():
        for name,param in adapters.items():
            param.copy_(loaded["weight:"+name])
            optimizer.state[param]={"step":loaded["step:"+name].clone(),
                 "exp_avg":loaded["exp_avg:"+name].to(param.device).clone(),
                 "exp_avg_sq":loaded["exp_avg_sq:"+name].to(param.device).clone()}
    torch.set_rng_state(loaded["rng:cpu"])
    if cuda:torch.cuda.set_rng_state(loaded["rng:cuda"],0)
    return list(m["history"]),m["initial_adapter_sha256"]
