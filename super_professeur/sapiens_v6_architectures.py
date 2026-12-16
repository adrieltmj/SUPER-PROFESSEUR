"""V6 stage 07: offline architecture comparison protocol; no model downloads."""
import math
from copy import deepcopy
from .sapiens_curriculum import digest
from .sapiens_independent import validate_hash
from .sapiens_training import MODEL,REVISION
from .sapiens_v4_selection import grade
from .sapiens_v5_audit import evidence
from .sapiens_v6_retention import probes,method_scores

PROFILES={
    "135m_base":(MODEL,135_000_000,"base",REVISION),
    "135m_retained":(MODEL,135_000_000,"adapted",REVISION),
    "360m_base":("HuggingFaceTB/SmolLM2-360M-Instruct",360_000_000,"base",None),
    "1700m_base":("HuggingFaceTB/SmolLM2-1.7B-Instruct",1_700_000_000,"base",None),
}
SOURCE_ADAPTER="8d9b73e9f3fd8188790726a45bc4b9051a39c283efce90d507a70b376d38158b"
MAX_GENERATION_TOKENS=64
MAX_CONTEXT_TOKENS=512

def footprint(profile):
    """Nominal weights only, decimal bytes, excluding runtime overhead."""
    if profile not in PROFILES:raise ValueError("Unknown profile")
    n=PROFILES[profile][1]
    return {"parameters_nominal":n,"fp32_bytes":4*n,"fp16_bytes":2*n,
            "int8_bytes":n,"int4_bytes":(n+1)//2,"runtime_measured":False}

def validate_revision(value):
    if not isinstance(value,str) or len(value)!=40 or any(c not in "0123456789abcdef" for c in value):
        raise ValueError("Immutable revision required")

def protocol(revisions):
    if not isinstance(revisions,dict) or set(revisions)!={"360m_base","1700m_base"}:
        raise ValueError("Pin candidate revisions before execution")
    profiles={}
    for key,(model,n,state,pin) in PROFILES.items():
        revision=pin if pin is not None else revisions[key]
        validate_revision(revision)
        profiles[key]={"model":model,"revision":revision,"state":state,
                       "adapter_sha256":SOURCE_ADAPTER if state=="adapted" else None,
                       "footprint":footprint(key)}
    return {"profiles":profiles,"development_sha256":digest(evidence()["development"]),
            "methods_sha256":digest(probes()),"context_tokens":MAX_CONTEXT_TOKENS,
            "max_new_tokens":MAX_GENERATION_TOKENS,"device":"cpu","dtype":"float32",
            "threads":2,"decoding":"greedy","batch_size":1,"trust_remote_code":False,
            "use_safetensors":True,"no_training":True,"final_holdout_scored":False}

def positive(v):
    return type(v) in (int,float) and math.isfinite(v) and v>0

def validate_observation(key,report,policy):
    profile=policy["profiles"][key]
    if not isinstance(report,dict) or report.get("profile")!=key or report.get("protocol_sha256")!=digest(policy):
        raise ValueError("Observation protocol mismatch")
    for name in ("model","revision","state","adapter_sha256"):
        if report.get(name)!=profile[name]:raise ValueError("Model lineage mismatch")
    for name in ("weights_sha256","tokenizer_sha256","environment_sha256","state_before_sha256","state_after_sha256"):
        validate_hash(report.get(name))
    if report["state_before_sha256"]!=report["state_after_sha256"] or report.get("training_performed") is not False:
        raise ValueError("Model changed during comparison")
    if report.get("device")!="cpu" or report.get("dtype")!="float32" or report.get("threads")!=2 or report.get("decoding")!="greedy":
        raise ValueError("Runtime configuration mismatch")
    state=report["state_before_sha256"]
    dev=report["development"];method=report["methods"]
    _,d=grade(evidence()["development"],dev,state,policy["development_sha256"])
    _,m=method_scores(probes(),method,state)
    t=report.get("telemetry")
    if not isinstance(t,dict) or any(not positive(t.get(k)) for k in ("elapsed_seconds","peak_rss_bytes","generated_tokens")):
        raise ValueError("Invalid telemetry")
    if type(t["generated_tokens"]) is not int or t["generated_tokens"]>76*MAX_GENERATION_TOKENS or type(t["peak_rss_bytes"]) is not int:
        raise ValueError("Invalid token or memory measurement")
    return {"development":d,"methods":m,"telemetry":deepcopy(t),
            "environment_sha256":report["environment_sha256"],"weights_sha256":report["weights_sha256"],
            "tokenizer_sha256":report["tokenizer_sha256"]}

def compare(revisions,reports):
    policy=protocol(revisions)
    if not isinstance(reports,dict) or set(reports)!=set(PROFILES):raise ValueError("Incomplete comparison")
    results={k:validate_observation(k,reports[k],policy) for k in PROFILES}
    if len({r["environment_sha256"] for r in results.values()})!=1:raise ValueError("Different runtime environments")
    # Same checkpoint family is not proof of identical pretraining.
    def vector(r):
        d,m,t=r["development"],r["methods"],r["telemetry"]
        return (d["correct"],m["correct"],-d["critical_failures"],-t["elapsed_seconds"],-t["peak_rss_bytes"])
    def dominates(a,b):
        x,y=vector(a),vector(b)
        return all(i>=j for i,j in zip(x,y)) and any(i>j for i,j in zip(x,y))
    frontier=[k for k,r in results.items() if not any(dominates(s,r) for j,s in results.items() if j!=k)]
    return {"protocol_sha256":digest(policy),"results":results,"pareto_profiles":frontier,
            "base_size_comparison":["135m_base","360m_base","1700m_base"],
            "adaptation_comparison":["135m_base","135m_retained"],
            "causal_size_effect_proven":False,"android_compatibility_verified":False,
            "independent_quality_verified":False,"automatic_promotion":False,"release_ready":False}
