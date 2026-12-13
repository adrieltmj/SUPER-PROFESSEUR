#!/usr/bin/env bash
# This runs ONLY after the operator has verified a provider-side stop deadline.
# All output is persistent. No provider or GitHub credentials are required here.
set -euo pipefail
umask 077
root="${1:?persistent run directory required}"
seconds="${2:?bounded duration required}"
[[ "$root" =~ ^/workspace/super-professeur-v5-[0-9a-f]{32}$ ]] || exit 2
[[ "$seconds" =~ ^[0-9]+$ ]] && (( seconds >= 120 && seconds <= 720 )) || exit 2
# Record a terminal exit code even when preparation fails or times out.
trap 'rc=$?; printf "%s\n" "$rc" > "$root/exit_code.tmp"; mv "$root/exit_code.tmp" "$root/exit_code"' EXIT
exec 9>/workspace/super-professeur-v5.lock
flock -n 9 || exit 3
export HF_HOME=/workspace/super-professeur-cache
export PIP_CACHE_DIR=/workspace/pip-cache
export HF_HUB_DISABLE_TELEMETRY=1 HF_HUB_DISABLE_IMPLICIT_TOKEN=1
export TOKENIZERS_PARALLELISM=false PYTHONUNBUFFERED=1
cd "$root/source"
# Bound the entire worker including preparation, downloads and actual training.
timeout --signal=TERM --kill-after=10s "${seconds}s" bash -euo pipefail -c '
    python -c "import torch; assert torch.cuda.is_available(); print(torch.cuda.get_device_name(0), flush=True)"
    python -m pip install --disable-pip-version-check ".[test]" transformers==4.48.3 huggingface-hub==0.28.1 safetensors==0.5.3
    python -m pytest -q tests/test_training_device.py tests/test_logos_real_cpu.py tests/test_logos_retention.py tests/test_logos_deep_learning.py tests/test_logos_expansion.py
    python -u -m super_professeur.logos_v5 --device cuda --confirm-training --allow-download --previous "$1/parent" --output "$1/output"
' worker "$root"
