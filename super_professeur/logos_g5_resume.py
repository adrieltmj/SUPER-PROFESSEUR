"""G5 continuation primitives, not a runnable training operator.

The original pilot allocates fresh LoRA weights; this module instead verifies
and restores the parent adapter. No CLI, optimizer step, provisioning or download.
A future operator must bind real data clearance, budgets and evaluation evidence.
"""
from pathlib import Path
from .logos_g5_adaptation_plan import plan, PROTOCOL
from .logos_omega_foundation import digest
from .logos_omega_gpu_exam import adapter_manifest, BASE_SHA
from .logos_v3_provider import ADAPTER_SHA, MANIFEST_SHA
from .logos_v3_offline_restore import tensor_digest
from .logos_omega_neural import parameter_digest
from .sapiens_training import encode

TENSORS = 112
PARAMETERS = 2523136

def preflight(cycle, tokenizer):
    """Validate all tokenized supervision against the fixed CPU plan."""
    if type(cycle) is not int or cycle not in (1,2):
        raise ValueError("Only two cycles are permitted")
    c = plan()["cycles"][cycle-1]
    if c["cycle"] != cycle or c["steps"] != 108 or len(c["rows"]) != 108:
        raise ValueError("Unexpected cycle size")
    if digest(c["rows"]) != c["curriculum_sha256"] or digest([c["rows"],c["origins"]]) != c["ordered_manifest_sha256"]:
        raise ValueError("Curriculum commitment mismatch")
    stats = []
    for row in c["rows"]:
        ids, labels = encode(tokenizer,row)
        if len(ids)!=len(labels) or not 1<len(ids)<=c["max_sequence_tokens"]:
            raise ValueError("Invalid sequence length")
        supervised = sum(v!=-100 for v in labels)
        prefix = len(ids)-supervised
        if not 0<supervised<len(ids) or labels[:prefix]!=[-100]*prefix or labels[prefix:]!=ids[prefix:] or labels[-1]!=tokenizer.eos_token_id:
            raise ValueError("Invalid supervision mask")
        stats.append({"id":row["id"],"tokens":len(ids),"supervised_tokens":supervised,
                      "encoding_sha256":digest([ids,labels])})
    total = sum(r["tokens"] for r in stats)
    if total>c["token_budget"]:
        raise ValueError("Cycle token budget exceeded")
    result = {"protocol":PROTOCOL,"cycle":cycle,
              "curriculum_sha256":c["curriculum_sha256"],"ordered_manifest_sha256":c["ordered_manifest_sha256"],
              "steps":c["steps"],"input_tokens":total,"supervised_tokens":sum(r["supervised_tokens"] for r in stats),
              "max_sequence_tokens":max(r["tokens"] for r in stats),"tokenized_examples":stats,
              "tokenizer_preflight_passed":True,"ready_to_train":False,
              "training_performed":False,"automatic_promotion":False}
    return {**result,"preflight_sha256":digest(result)}


def inspect_v3_parent(path):
    """Verify the immutable saved parent before any runtime loading."""
    path=Path(path)
    files=adapter_manifest(path,MANIFEST_SHA)
    if {f.name for f in path.iterdir()} != set(files)|{"manifest.json"}:
        raise ValueError("Unexpected checkpoint contents")
    evidence=tensor_digest(path/"adapter_model.safetensors")
    if (evidence["tensors"],evidence["parameters"],evidence["serialized_parameter_sha256"])!=(TENSORS,PARAMETERS,ADAPTER_SHA):
        raise ValueError("Pinned parent tensor identity mismatch")
    return {"manifest_sha256":MANIFEST_SHA,"adapter_sha256":ADAPTER_SHA,
            "files":files,**evidence,"training_performed":False}


def _verify_loaded(model, state_dict, *, base_sha, adapter_sha, expected_parameters,
                   expected_tensors, trainable):
    """Check actual loaded weights, not only names in a manifest."""
    state=state_dict(model)
    params=dict(model.named_parameters())
    lora={k:v for k,v in params.items() if "lora_" in k}
    frozen={k:v for k,v in params.items() if "lora_" not in k}
    active={k:v for k,v in params.items() if v.requires_grad}
    if not frozen or not lora or any(v.requires_grad for v in frozen.values()):
        raise ValueError("Unexpected base or adapter parameters")
    if len(state)!=expected_tensors or len(lora)!=expected_tensors or any("lora_" not in k for k in state):
        raise ValueError("Unexpected adapter tensor inventory")
    if sum(v.numel() for v in lora.values())!=expected_parameters or sum(v.numel() for v in state.values())!=expected_parameters:
        raise ValueError("Unexpected adapter parameter count")
    if (set(active)!=set(lora) if trainable else bool(active)):
        raise ValueError("Unexpected trainable parameter set")
    if parameter_digest(frozen)!=base_sha or parameter_digest(state)!=adapter_sha:
        raise ValueError("Runtime parameter commitment mismatch")
    return {"base_sha256":base_sha,"adapter_sha256":adapter_sha,"adapter_parameters":expected_parameters,
            "adapter_tensors":expected_tensors,"trainable_parameters":sum(v.numel() for v in active.values())}


def load_v3_parent(base, path, *, confirm_restore=False):
    """Load verified V3 into an already loaded base; no weight updates.

    Intended for a separately approved operator. Does not provision hardware.
    Caller must not pass an already adapted model.
    """
    if confirm_restore is not True:
        raise ValueError("Explicit parent restore confirmation required")
    if hasattr(base,"peft_config") or getattr(base.config,"model_type",None)!="qwen2":
        raise ValueError("Expected unadapted Qwen2 base")
    source=inspect_v3_parent(path)
    from peft import PeftModel
    from peft.utils import get_peft_model_state_dict
    model=PeftModel.from_pretrained(base,Path(path),is_trainable=True,local_files_only=True)
    model.eval()
    evidence=_verify_loaded(model,get_peft_model_state_dict,base_sha=BASE_SHA,adapter_sha=ADAPTER_SHA,
                           expected_parameters=PARAMETERS,expected_tensors=TENSORS,trainable=True)
    if inspect_v3_parent(path)!=source:
        raise ValueError("Parent checkpoint changed during restore")
    return model,{**evidence,"manifest_sha256":MANIFEST_SHA,"parent_identity_verified":True,
                  "ready_to_train":False,"training_performed":False,"automatic_promotion":False}
