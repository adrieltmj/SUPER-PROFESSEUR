"""Pinned R1 evidence gate. No runtime training authorization is granted here."""
import json
import math
from .sapiens_curriculum import digest
from .sapiens_v5_qualification import verified_members
from .sapiens_v6_error_audit import tensor_fingerprints

TRAINING_ENABLED=False
PLAN_SHA="9d8c6379989eda8c535452b9632813f7ed1389a4c48e14fbb69b929f261815b8"
REPORT_SHA="d3de2ff4a53357763d14fd4e458fd4c2df12ee35971ed4d30330aa38ed0b93e9"
ARCHIVE_SHA="08265a6db3decf3588ff9a1a955ea761ca8433963a2aa18d2f739af44741780f"
V3_SHA="0c37967a0d5af8f4fb22a8a716bad44d180a57727aa29fb9e83f73cc59e941ca"
NAMES=("preflight.json","preflight.sha256","development.json","methods.json",
       "baseline.safetensors","perturbation-baseline.safetensors")

def verified_preflight(archive,v3_archive,commitment,report_sha):
    """Read pinned artifacts, regrade all observations, compare actual tensor bytes."""
    from .sapiens_v6_runner import validate_preflight,verify_baseline
    from .sapiens_v6_reinforced import reinforced_plan
    from .sapiens_v6_retention import RetentionGate
    if commitment!=PLAN_SHA or report_sha!=REPORT_SHA or digest(reinforced_plan())!=PLAN_SHA:
        raise ValueError("Unapproved diagnostic identity")
    m=verified_members(archive,ARCHIVE_SHA,NAMES)
    r=json.loads(m["preflight.json"])
    if m["preflight.sha256"].decode().strip()!=REPORT_SHA:raise ValueError("Unapproved report")
    validate_preflight(r,PLAN_SHA,REPORT_SHA,"reinforced")
    info=r["tokenizer"]
    if (info["positives"],info["negatives"],info["evaluation_checks"])!=(96,40,76):
        raise ValueError("Unexpected tokenizer counts")
    if any(type(info[k]) is not int or not 1<=info[k]<=512 for k in ("max_positive_tokens","max_negative_tokens")) or not 1<=info["max_evaluation_prefix_tokens"]<=448:
        raise ValueError("Context overflow")
    loss=r["forward_loss"]
    if type(loss) not in (float,int) or not math.isfinite(loss) or loss<0:raise ValueError("Invalid forward loss")
    source=verified_members(v3_archive,V3_SHA,("adapter.safetensors",))
    ref=tensor_fingerprints(source["adapter.safetensors"])
    if len(ref)!=120 or any(tensor_fingerprints(m[n])!=ref for n in NAMES[-2:]):
        raise ValueError("Original tensor values not preserved")
    d=json.loads(m["development.json"]);methods=json.loads(m["methods.json"])
    verify_baseline({"development":d,"methods":methods},r["baseline_observations_sha256"])
    gate=RetentionGate(r["initial_adapter_sha256"],r["base_sha256"])
    gate.observe(0,r["initial_adapter_sha256"],r["base_sha256"],d,methods)
    return r
