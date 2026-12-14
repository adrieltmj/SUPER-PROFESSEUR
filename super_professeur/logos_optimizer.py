"""Compare completed LOGOS pilot reports without launching a model or paid compute."""
import argparse
import json
import math
from pathlib import Path
from .logos_teacher import pack_curriculum, verified_examples
from .logos_adaptive import _answer
from .logos_neural import paired

def _positive(value):
    if type(value) not in (int,float) or not math.isfinite(value) or value<=0:
        raise ValueError("Invalid positive metric")
    return value

def _evaluate_report(report, split):
    key="development" if split=="validation" else "transfer"
    cases=verified_examples(pack_curriculum()[split],split)
    block=report[key]
    for phase in ("before","after"):
        r=block[phase]
        if r["total"]!=48 or r["completed"]!=48 or len(r["records"])!=48:
            raise ValueError("Incomplete evaluation")
        for actual,expected in zip(r["records"],cases):
            if (actual["id"],actual["topic"],actual["language"])!=(expected["id"],expected["topic"],expected["language"]):
                raise ValueError("Unexpected evaluation case")
            if actual["completed"] is not True:
                raise ValueError("Incomplete case")
            answer=_answer(actual["answer"],expected["topic"])
            correct=answer is not None and answer==_answer(expected["expected"],expected["topic"])
            if actual["correct"] is not correct:
                raise ValueError("Incorrect reported score")
        if r["correct"]!=sum(x["correct"] for x in r["records"]):
            raise ValueError("Invalid total score")
    comparison=paired(block["before"],block["after"])
    if block["comparison"]!=comparison:
        raise ValueError("Inconsistent paired comparison")
    return comparison

def _metrics(report,strategy,hourly_rate):
    m=report["manifest"]
    training=report["training"]
    if m["strategy"]!=strategy or report["training_performed"] is not True:
        raise ValueError("Expected completed training report")
    if m["held_out_used"] is not False or report["automatic_promotion"] is not False:
        raise ValueError("Unexpected training policy")
    if training["weights_changed"] is not True or training["base_unchanged"] is not True:
        raise ValueError("Weight integrity not reported")
    if m["examples"]!=training["examples"] or training["epochs"]!=1:
        raise ValueError("Inconsistent training size")
    if type(m["examples"]) is not int or not 8<=m["examples"]<=192:
        raise ValueError("Invalid example count")
    if type(m["input_tokens"]) is not int or type(m["supervised_tokens"]) is not int:
        raise ValueError("Invalid token count")
    if not 0<m["supervised_tokens"]<=m["input_tokens"]<=m["token_budget"]<=98304:
        raise ValueError("Invalid token budget")
    dev=_evaluate_report(report,"validation")
    transfer=_evaluate_report(report,"transfer")
    seconds=_positive(report["timing"]["pilot_seconds"])
    training_seconds=_positive(report["timing"]["training_seconds"])
    if training_seconds>seconds:
        raise ValueError("Inconsistent timing")
    gain=transfer["after_correct"]-transfer["before_correct"]
    estimate=seconds*hourly_rate/3600 if hourly_rate is not None else None
    return {"development":dev,"transfer":transfer,"net_transfer_gain":gain,
            "input_tokens":m["input_tokens"],"supervised_tokens":m["supervised_tokens"],
            "pilot_seconds":seconds,"training_seconds":training_seconds,
            "net_gain_per_1000_input_tokens":1000*gain/m["input_tokens"],
            "net_gain_per_minute":60*gain/seconds,
            "estimated_pilot_compute_usd":estimate,
            "net_gain_per_estimated_dollar":gain/estimate if estimate else None}

def compare_reports(adaptive,uniform,hourly_rate=None):
    """Descriptive matched comparison, not statistical proof or actual invoice."""
    if hourly_rate is not None:
        _positive(hourly_rate)
        if adaptive["device"]!="cuda" or uniform["device"]!="cuda":
            raise ValueError("GPU cost estimates require CUDA reports")
    for key in ("model","revision","device"):
        if adaptive[key]!=uniform[key]:
            raise ValueError("Different base configuration")
    for key in ("examples","token_budget","max_length"):
        if adaptive["manifest"][key]!=uniform["manifest"][key]:
            raise ValueError("Different planned budgets")
    for key in ("base_before_sha256","adapter_before_sha256","optimizer_steps","epochs"):
        if adaptive["training"][key]!=uniform["training"][key]:
            raise ValueError("Different initial state or training schedule")
    a=_metrics(adaptive,"adaptive",hourly_rate)
    b=_metrics(uniform,"uniform",hourly_rate)
    for split in ("development","transfer"):
        if adaptive[split]["before"]!=uniform[split]["before"]:
            raise ValueError("Different baseline predictions")
    return {"adaptive":a,"uniform":b,
            "adaptive_minus_uniform_transfer_correct":a["transfer"]["after_correct"]-b["transfer"]["after_correct"],
            "adaptive_minus_uniform_input_tokens":a["input_tokens"]-b["input_tokens"],
            "adaptive_minus_uniform_seconds":a["pilot_seconds"]-b["pilot_seconds"],
            "adaptive_no_transfer_regression":a["transfer"]["regressions"]==0,
            "automatic_promotion":False,"actual_billing_verified":False,
            "scope":"single matched pilot; shared templates; no causal or statistical guarantee"}

def _load(path):
    with Path(path).open("rb") as f:
        raw=f.read(2*1024*1024+1)
    if len(raw)>2*1024*1024:
        raise ValueError("Oversized report")
    return json.loads(raw)

if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("adaptive",type=Path)
    parser.add_argument("uniform",type=Path)
    parser.add_argument("--hourly-rate",type=float)
    args=parser.parse_args()
    print(json.dumps(compare_reports(_load(args.adaptive),_load(args.uniform),args.hourly_rate),indent=2))
