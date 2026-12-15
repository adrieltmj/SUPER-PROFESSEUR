"""Arithmetic lower-bound planning for operator-selected model revisions."""
import re
import math
from .science import digest
GIB=1024**3

def estimate(model,revision,parameters,mode,context,batch,free_vram_gib,free_disk_gib):
    if not isinstance(model,str) or not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+",model) or not isinstance(revision,str) or not re.fullmatch(r"[0-9a-f]{40}",revision):
        raise ValueError("Explicit repository and immutable commit required")
    if type(parameters) is not int or not 100_000_000<=parameters<=100_000_000_000 or mode not in ("lora","qlora") or type(context) is not int or not 128<=context<=32768 or type(batch) is not int or not 1<=batch<=16:
        raise ValueError("Invalid model configuration")
    if any(type(x) not in (int,float) or not math.isfinite(x) or not 0<x<=10000 for x in (free_vram_gib,free_disk_gib)):
        raise ValueError("Invalid resource estimate")
    weight=(parameters+1)//2 if mode=="qlora" else 2*parameters
    # Full BF16 weights may be downloaded even for QLoRA.
    download=2*parameters
    data={"model":model,"revision":revision,"nominal_parameters":parameters,"mode":mode,"context":context,"batch":batch,
          "ideal_base_weight_bytes":weight,"nominal_bf16_download_bytes":download,
          "weight_floor_fits_vram":free_vram_gib*GIB>=weight,"nominal_download_fits_disk":free_disk_gib*GIB>=download,
          "activation_memory_estimated":False,"model_revision_verified":False,"license_verified":False,
          "runtime_compatibility_verified":False,"training_qualified":False}
    return data|{"plan_sha256":digest(data)}
