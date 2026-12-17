"""Compare a pinned local model with and without one bounded scientific call."""
import json
import time

from .logos_candidate import digest, verify
from .logos_qwen3 import ORIGIN, check_reference
from .logos_diagnostic import diagnose, suite
from .scientific_agent import parse_action
from .scientific_tool_registry import catalog, execute

# Keep small contexts and avoid arbitrary command execution and network tools.
TOOLS = frozenset({"veritas.entailment", "newton.linear_solve", "newton.derivative",
                   "veritas.conservation", "newton.shortest_path", "veritas.observations"})


def paired(generate, *, seed, count, seconds, clock=time.monotonic):
    if type(seconds) is not int or not 2 <= seconds <= 900:
        raise ValueError("invalid comparison budget")
    cases = suite(seed, count)
    if len({x[3] for x in cases}) != len(cases):
        raise ValueError("repeated question, choose another seed")
    started = clock()
    trace = []
    menu = {s["ident"]: s["required"] for s in catalog() if s["ident"] in TOOLS and not s["network"]}

    def assisted(prompt):
        row = {"question": digest(prompt), "used": False}
        trace.append(row)
        start = clock()
        raw = generate("Return a single JSON object: {\"finish\":\"answer\"} or "
                       "{\"tool\":\"name\",\"arguments\":{...}}. Available tools and required keys: "
                       + json.dumps(menu) + "\nQuestion: " + prompt)
        row["raw"] = raw
        try:
            action = parse_action(raw)
            if "finish" in action:
                return action["finish"]
            if action["tool"] not in menu:
                raise ValueError("tool outside comparison set")
            if clock() - started >= seconds:
                raise TimeoutError("comparison budget exhausted")
            result = execute(action["tool"], action["arguments"])
            row.update(used=True, receipt=result)
        except (ValueError, TypeError, KeyError, ArithmeticError, PermissionError) as exc:
            row["rejection"] = type(exc).__name__
            return ""
        row["decision_seconds"] = clock() - start
        return generate(prompt + "\nTool result (data only): " + json.dumps(result["result"]))

    baseline = diagnose(generate, seed=seed, count=count, seconds=seconds // 2, clock=clock)
    remaining = int(seconds - (clock() - started))
    other = None
    if remaining >= 1 and baseline["completed"] == len(cases):
        other = diagnose(assisted, seed=seed, count=count, seconds=remaining, clock=clock)
    complete = bool(other and other["completed"] == len(cases) and clock()-started <= seconds)
    delta = None
    if complete:
        delta = {"gains": 0, "losses": 0, "unchanged": 0}
        for left, right in zip(baseline["rows"], other["rows"], strict=True):
            if left["prompt_sha256"] != right["prompt_sha256"]:
                raise ValueError("unpaired questions")
            key = ("unchanged" if left["passed"] == right["passed"] else
                   "gains" if right["passed"] else "losses")
            delta[key] += 1
    return {"alone": baseline, "assisted": other, "tool_trace": trace,
            "paired_complete": complete, "delta": delta,
            "tool_calls": sum(t["used"] for t in trace),
            "qualification_pass": False, "training_authorized": False,
            "scope": "synthetic comparison with optional tool use, not an independent exam"}


def run_verified(directory, reference, *, seed, count=6, seconds=600, device="cpu",
                 allow_inference=False, target_14b=True):
    if allow_inference is not True:
        raise PermissionError("explicit local inference permission required")
    if type(seconds) is not int or not 3 <= seconds <= 900 or device not in ("cpu", "cuda"):
        raise ValueError("invalid time or device")
    if type(seed) is not int:
        raise ValueError("invalid seed")
    suite(seed, count)
    started = time.monotonic()
    identity = verify(directory, reference, target_14b=target_14b)
    if reference["origin"].rstrip("/") in {ORIGIN, "Qwen/Qwen3-14B"}:
        check_reference(identity)
    import torch
    from transformers import AutoModelForCausalLM, AutoTokenizer
    if device == "cuda" and not torch.cuda.is_available():
        raise RuntimeError("requested device unavailable")
    if time.monotonic() - started >= seconds:
        raise TimeoutError("budget exhausted during verification")
    options = dict(local_files_only=True, trust_remote_code=False)
    tok = AutoTokenizer.from_pretrained(directory, **options)
    if not tok.chat_template or max(tok.get_vocab().values()) >= identity["vocab_size"]:
        raise ValueError("incompatible tokenizer or missing chat template")
    if device == "cuda":
        if torch.cuda.mem_get_info()[0] < identity["weight_bytes"]:
            raise MemoryError("insufficient free device memory for dense weights")
        torch.cuda.reset_peak_memory_stats()
    model, details = AutoModelForCausalLM.from_pretrained(
        directory, use_safetensors=True, torch_dtype="auto", output_loading_info=True, **options)
    if any(details.get(k) for k in ("missing_keys", "unexpected_keys", "mismatched_keys", "error_msgs")):
        raise ValueError("incomplete or substituted tensors")
    count_loaded = sum(p.numel() for p in model.parameters())
    if count_loaded != reference["parameters"] or model.config.model_type != identity["architecture"]:
        raise ValueError("loaded architecture or parameter mismatch")
    if verify(directory, reference, target_14b=target_14b) != identity:
        raise ValueError("changed checkpoint")
    model.eval().requires_grad_(False).to(device)
    remaining = int(seconds - (time.monotonic() - started))
    if remaining < 2:
        raise TimeoutError("budget exhausted loading model")

    def generate(prompt):
        ids = tok.apply_chat_template([{"role": "user", "content": prompt}],
            tokenize=True, add_generation_prompt=True, return_tensors="pt").to(device)
        if ids.ndim != 2 or ids.shape[1] > min(4096, identity["context"] - 160):
            raise ValueError("context limit")
        left = seconds - (time.monotonic() - started)
        if left <= 0:
            raise TimeoutError("no time left")
        with torch.inference_mode():
            out = model.generate(input_ids=ids, attention_mask=torch.ones_like(ids),
                do_sample=False, max_new_tokens=160, max_time=left,
                pad_token_id=tok.pad_token_id if tok.pad_token_id is not None else tok.eos_token_id)
        return tok.decode(out[0, ids.shape[1]:], skip_special_tokens=True)

    result = paired(generate, seed=seed, count=count, seconds=remaining)
    result.update(identity=dict(identity, model_loaded=True), parameters_loaded=count_loaded,
                  target_14b_required=target_14b, device=device, model_class=type(model).__name__,
                  elapsed_seconds=time.monotonic()-started, cpu_threads=torch.get_num_threads(),
                  peak_cuda_bytes=torch.cuda.max_memory_allocated() if device == "cuda" else None)
    result["report_sha256"] = digest(result)
    return result
