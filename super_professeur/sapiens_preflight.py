"""Read-only resource diagnostic, without model downloads or GPU allocation."""
import argparse
import importlib.metadata
import json
import math
import shutil
from pathlib import Path
from .sapiens_gpu_training import configuration
GIB=1024**3

def estimate(config):
    # Nominal parameter count, not actual runtime peak.
    count=135_000_000 if config["model"].endswith("135M-Instruct") else 1_500_000_000
    training_examples=2016 if config.get("version")=="unified-gpu-v1" else 384
    return {"nominal_parameters":count,"training_examples_upper_bound":training_examples,"base_weight_bytes_ideal":math.ceil(count*(0.5 if config["mode"]=="qlora" else 2)),
            "max_optimizer_steps":math.ceil(training_examples/config["batch"])*config["epochs"],
            "minimum_free_vram_bytes":6*GIB,"suggested_free_disk_bytes":10*GIB,
            "peak_vram_estimated":False,"cost_estimated":False}

def probe(config,path):
    path=Path(path)
    if not path.is_dir():
        raise ValueError("Existing output volume directory required")
    versions={}
    for name in ("torch","transformers","peft","accelerate","safetensors","bitsandbytes"):
        try:
            versions[name]=importlib.metadata.version(name)
        except importlib.metadata.PackageNotFoundError:
            versions[name]=None
    needed=["torch","transformers","peft","accelerate","safetensors"]+(["bitsandbytes"] if config["mode"]=="qlora" else [])
    hardware={"cuda_available":False,"visible_devices":0,"free_vram_bytes":0}
    if versions["torch"]:
        import torch
        hardware["cuda_available"]=torch.cuda.is_available()
        hardware["visible_devices"]=torch.cuda.device_count()
        if hardware["cuda_available"] and hardware["visible_devices"]==1:
            free,total=torch.cuda.mem_get_info(0)
            hardware.update(free_vram_bytes=free,total_vram_bytes=total,gpu=torch.cuda.get_device_name(0),bf16=torch.cuda.is_bf16_supported())
    e=estimate(config)
    disk=shutil.disk_usage(path).free
    checks={"dependencies_present":all(versions[n] for n in needed),"single_cuda_device":hardware["cuda_available"] and hardware["visible_devices"]==1,
            "vram_floor":hardware["free_vram_bytes"]>=e["minimum_free_vram_bytes"],"disk_floor":disk>=e["suggested_free_disk_bytes"]}
    return {"configuration":config,"estimates":e,"hardware":hardware,"versions":versions,"disk_free_bytes":disk,"checks":checks,
            "preliminary_pass":all(checks.values()),"gpu_smoke_test_passed":False,"training_started":False}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--profile",default="smol135")
    p.add_argument("--mode",default="lora")
    p.add_argument("--epochs",type=int,default=1)
    p.add_argument("--batch",type=int,default=1)
    p.add_argument("--volume",type=Path,required=True)
    a=p.parse_args()
    print(json.dumps(probe(configuration(a.profile,a.mode,a.epochs,a.batch),a.volume),indent=2))

if __name__=="__main__":
    main()
