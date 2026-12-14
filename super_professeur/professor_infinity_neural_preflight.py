"""RC3: read-only LOGOS V3 qualification preflight.

No checkpoint load, download, training, provisioning or inference. Installed
metadata alone does not prove import compatibility. GPU inspection is opt-in.
"""
import argparse
from importlib import metadata
import json
from .logos_omega_gpu_diagnostic import MODEL, REVISION
from .logos_omega_gpu_exam import BASE_SHA, adapter_manifest
from .logos_v3_provider import ADAPTER_SHA, MANIFEST_SHA

DEPENDENCIES=("torch","transformers","peft","safetensors","accelerate")
MIN_FREE_VRAM=20*1024**3

def installed():
    result={}
    for name in DEPENDENCIES:
        try:
            result[name]=metadata.version(name)
        except metadata.PackageNotFoundError:
            result[name]=None
    return result

def inspect_gpu():
    import torch
    count=torch.cuda.device_count()
    if not torch.cuda.is_available() or count!=1:
        return {"status":"dedicated_cuda_required","device_count":count}
    bf16=bool(torch.cuda.is_bf16_supported())
    free,total=torch.cuda.mem_get_info(0)
    return {"status":"eligible_hint" if bf16 and free>=MIN_FREE_VRAM else "insufficient",
            "device_count":count,"bf16_supported":bf16,
            "free_vram_bytes":free,"total_vram_bytes":total}

def report(*,adapter=None,gpu_probe=False):
    if type(gpu_probe) is not bool:
        raise ValueError("Invalid GPU probe flag")
    deps=installed()
    missing=[k for k,v in deps.items() if v is None]
    artifact="not_checked"
    if adapter is not None:
        try:
            adapter_manifest(adapter,MANIFEST_SHA)
            artifact="manifest_files_matched"
        except (ValueError,OSError,TypeError,RecursionError):
            artifact="rejected"
    gpu={"status":"not_requested"}
    if gpu_probe:
        try:
            gpu=inspect_gpu()
        except (ImportError,OSError,RuntimeError,AttributeError,ValueError):
            gpu={"status":"unavailable"}
    blockers=[]
    if missing:
        blockers.append("missing_dependencies")
    if artifact!="manifest_files_matched":
        blockers.append("adapter_manifest_not_verified")
    if gpu["status"]!="eligible_hint":
        blockers.append("gpu_not_preflight_eligible")
    return {"schema_version":1,"model":MODEL,"revision":REVISION,
            "expected_base_parameter_sha256":BASE_SHA,
            "expected_adapter_parameter_sha256":ADAPTER_SHA,
            "expected_manifest_sha256":MANIFEST_SHA,
            "dependencies":deps,"missing_dependencies":missing,
            "adapter_status":artifact,"gpu":gpu,"blockers":blockers,
            "preflight_eligible":not blockers,
            "parameter_identity_verified":False,"base_cache_verified":False,
            "inference_performed":False,"training_performed":False,
            "independent_exam_performed":False,"neural_certified":False,
            "automatic_promotion":False}

def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--adapter",help="Existing local pinned adapter directory")
    parser.add_argument("--gpu-probe",action="store_true",help="Inspect existing CUDA device; never lease one")
    args=parser.parse_args(argv)
    result=report(adapter=args.adapter,gpu_probe=args.gpu_probe)
    print(json.dumps(result,indent=2,sort_keys=True))
    return 0 if result["preflight_eligible"] else 1

if __name__=="__main__":
    raise SystemExit(main())
