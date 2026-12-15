"""Offline-first V2 execution preflight and bounded local subprocess.

The operator must provision the cached base model and neural dependencies.
No network downloads, remote provisioning or deployment are performed here.
"""
import argparse
import importlib.util
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

MODEL = "HuggingFaceTB/SmolLM2-135M-Instruct"
REVISION = "12fd25f77366fa6b3b4b768ec3050bf629380bac"
MIN_DISK = 2 * 1024**3


def preflight(output):
    output = Path(output)
    parent = output.parent
    missing = [name for name in ("torch", "transformers", "safetensors", "huggingface_hub", "numpy")
               if importlib.util.find_spec(name) is None]
    checks = {"dependencies_present": not missing, "new_output": not output.exists() and not output.is_symlink(),
              "output_parent_exists": parent.is_dir(),
              "disk_ok": parent.is_dir() and shutil.disk_usage(parent).free >= MIN_DISK,
              "local_checkpoint_present": False}
    if not missing:
        try:
            from huggingface_hub import snapshot_download
            snapshot = Path(snapshot_download(MODEL, revision=REVISION, local_files_only=True))
            checks["local_checkpoint_present"] = (
                (snapshot/"config.json").is_file() and
                (snapshot/"tokenizer_config.json").is_file() and
                (snapshot/"tokenizer.json").is_file() and
                (snapshot/"model.safetensors").is_file())
        except Exception:
            # Missing cache or broken local dependency: do not attempt a download.
            pass
    return {"checks": checks, "missing_dependencies": missing,
            "ready": all(checks.values()), "download_authorized": False,
            "training_performed": False,
            "scope": "file/dependency preflight; not a RAM or model-load guarantee"}


def run(output, minutes):
    if type(minutes) is not int or not 1 <= minutes <= 30:
        raise ValueError("Choose a 1–30 minute local execution deadline")
    result = preflight(output)
    if not result["ready"]:
        return {"status": "blocked", "preflight": result,
                "qualification_confirmed": False, "automatic_promotion": False}
    env = dict(os.environ, HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1",
               HF_HUB_DISABLE_TELEMETRY="1", HF_HUB_DISABLE_IMPLICIT_TOKEN="1",
               OMP_NUM_THREADS="2", MKL_NUM_THREADS="2")
    try:
        process = subprocess.run(
            [sys.executable, "-m", "super_professeur.sapiens_training_v2",
             "--execute", "--output", str(output)],
            env=env, timeout=minutes*60, check=False)
    except subprocess.TimeoutExpired:
        return {"status": "timeout", "deadline_minutes": minutes,
                "qualification_confirmed": False, "automatic_promotion": False}
    except OSError as exc:
        return {"status": "launch_error", "error_type": type(exc).__name__,
                "qualification_confirmed": False, "automatic_promotion": False}
    return {"status": "completed" if process.returncode==0 else "failed",
            "returncode": process.returncode, "deadline_minutes": minutes,
            "qualification_confirmed": False, "automatic_promotion": False}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--output", type=Path, required=True)
    p.add_argument("--execute", action="store_true")
    p.add_argument("--minutes", type=int, default=15)
    args = p.parse_args()
    result = run(args.output, args.minutes) if args.execute else preflight(args.output)
    print(json.dumps(result, indent=2))
    return 0 if result.get("ready") or result.get("status") == "completed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
