"""One-shot baseline inference for V7; no optimizer, backward pass or weight update."""
import json
import os
import tempfile
import time
from collections import defaultdict
from pathlib import Path

from super_professeur.sapiens_cpu import CPUModel
from super_professeur.sapiens_curriculum import digest
from super_professeur.sapiens_training import MODEL, REVISION, tensor_digest
from super_professeur.sapiens_v3_runner import resource_check, restore
from super_professeur.sapiens_v5_runner import unpack_source
from super_professeur.sapiens_v5_audit import evidence
from super_professeur.sapiens_v6_r1_approval import verified_preflight, PLAN_SHA, REPORT_SHA
from super_professeur.sapiens_v6_runner import prepare, runtime_identity, observed
from super_professeur.sapiens_v6_retention import RetentionGate, probes
from super_professeur.sapiens_v7_approval import TRAINING_ENABLED
from super_professeur.sapiens_v7_qualification import EVALUATION_ENABLED
from super_professeur.sapiens_v7_readiness import audit_readiness
from super_professeur.sapiens_v7_exploration import plan
from super_professeur.sapiens_v7_corpus import generate
from super_professeur.sapiens_v7_progression import curriculum, correct

def main():
    if (os.environ.get("GITHUB_ACTIONS") != "true"
            or os.environ.get("GITHUB_REPOSITORY") != "adrieltmj/SUPER-PROFESSEUR"
            or os.environ.get("GITHUB_REF") != "refs/heads/diagnostic/v7-cpu-once-20261216"
            or os.environ.get("GITHUB_EVENT_NAME") != "push"
            or os.environ.get("GITHUB_RUN_ATTEMPT") != "1"):
        raise PermissionError("Not the authorized one-shot execution")
    event = json.loads(Path(os.environ["GITHUB_EVENT_PATH"]).read_text())
    if (event.get("created") is not True or event.get("deleted") is not False
            or event.get("after") != os.environ["GITHUB_SHA"]
            or event.get("head_commit", {}).get("message") != "Authorize one SAPIENS V7 CPU diagnostic only 15 minutes"):
        raise PermissionError("Wrong authorization event")
    if TRAINING_ENABLED is not False or EVALUATION_ENABLED is not False:
        raise PermissionError("Training and qualification locks must remain closed")
    remaining = 830 - (time.time() - int(os.environ["DIAGNOSTIC_START"]))
    if remaining < 110:
        raise TimeoutError("Insufficient budget")
    deadline = time.monotonic() + remaining
    started = time.monotonic()
    v3, v5, r1, r2 = map(Path, ("v3.zip", "v5.zip", "r1.zip", "r2.zip"))
    out = Path("diagnostic-report")
    out.mkdir(exist_ok=False)
    def write(name, value):
        (out / name).write_text(json.dumps(value, indent=2, allow_nan=False), encoding="utf-8")
    historical = audit_readiness(v3, v5, r1, r2)
    prior = verified_preflight(r1, v3, PLAN_SHA, REPORT_SHA)
    resources = resource_check()
    write("historical-readiness.json", historical)
    with tempfile.TemporaryDirectory() as tmp:
        directory = Path(tmp)
        previous, hashes = unpack_source(v3, directory)
        cpu = CPUModel(MODEL, REVISION, allow_download=True)
        cpu.torch.use_deterministic_algorithms(True)
        adapters = restore(cpu, directory / "adapter.safetensors", previous)
        frozen = {n:p for n,p in cpu.model.named_parameters() if not p.requires_grad}
        actual = {n:p for n,p in cpu.model.named_parameters() if p.requires_grad}
        if set(actual) != set(adapters) or any(actual[n] is not adapters[n] for n in actual):
            raise RuntimeError("Unexpected adapter tensors")
        if any(p.device.type != "cpu" or p.dtype != cpu.torch.float32 for p in cpu.model.parameters()):
            raise RuntimeError("Non-CPU or non-float32 model")
        initial, base = tensor_digest(adapters), tensor_digest(frozen)
        info, _ = prepare(cpu.tokenizer, "reinforced")
        env, tok = runtime_identity(cpu)
        if initial != plan()["initial_adapter_sha256"] or initial != prior["initial_adapter_sha256"]:
            raise RuntimeError("Incorrect initial adapter")
        if any(prior[k] != v for k,v in (("base_sha256",base),("source_hashes",hashes),("tokenizer",info),("tokenizer_sha256",tok))):
            raise RuntimeError("Historical model or tokenizer identity mismatch")
        for p in cpu.model.parameters():
            p.requires_grad_(False)
        cpu.model.eval()
        corpus = generate()
        lens = [len(cpu.tokenizer.apply_chat_template(
            [{"role":"user","content":r["prompt"]},{"role":"assistant","content":r["chosen"]}],
            tokenize=True, add_generation_prompt=False)) for r in corpus]
        if len(lens) != 224 or min(lens) < 1 or max(lens) > 512:
            raise ValueError("V7 corpus context bound failed")
        dev = observed(cpu, adapters, evidence()["development"], deadline)
        methods = observed(cpu, adapters, probes(), deadline)
        baseline = RetentionGate(initial, base).observe(0, initial, base, dev, methods)
        if tensor_digest(adapters) != initial or tensor_digest(frozen) != base:
            raise RuntimeError("Weights changed during baseline")
        write("baseline.json", {"development":dev,"methods":methods,"summary":baseline})
        rows = curriculum()["feedback"]
        feedback = observed(cpu, adapters, rows, deadline)
        scores = defaultdict(lambda: {"correct":0,"total":0})
        for row, record in zip(rows, feedback["records"]):
            ok = bool(correct(row, record["output"]))
            for key in ("overall",row["family"],row["language"],row["family"]+"/"+row["language"]):
                scores[key]["correct"] += int(ok)
                scores[key]["total"] += 1
        if scores["overall"]["total"] != 56:
            raise RuntimeError("Incomplete V7 feedback baseline")
        if tensor_digest(adapters) != initial or tensor_digest(frozen) != base:
            raise RuntimeError("Weights changed during V7 inference")
        write("feedback.json", {"observations":feedback,"scores":dict(scores)})
        match = env == prior["environment_sha256"]
        obs_match = digest([dev,methods]) == prior["baseline_observations_sha256"]
        write("diagnostic.json", {
            "complete":True,"scope":"V7 pre-training baseline inference; not independent qualification",
            "run_id":os.environ["GITHUB_RUN_ID"],"commit_sha":os.environ["GITHUB_SHA"],
            "model":MODEL,"revision":REVISION,"device":"cpu","dtype":"float32",
            "base_sha256":base,"initial_adapter_sha256":initial,"weights_unchanged":True,
            "environment_sha256":env,"tokenizer_sha256":tok,"runtime_matches_historical_r1":match,
            "historical_observations_reproduced":obs_match,"corpus_tokenizer_checked":True,
            "corpus_examples":len(lens),"max_corpus_tokens":max(lens),"feedback_scores":dict(scores),
            "resources":resources,"elapsed_inference_session_seconds":time.monotonic()-started,
            "training_performed":False,"optimizer_steps":0,"qualification_performed":False,
            "training_enabled":False,"evaluation_enabled":False,"release_ready":False})
        print((out/"diagnostic.json").read_text())

if __name__ == "__main__":
    main()
