#!/usr/bin/env bash
set -Eeuo pipefail
umask 077
root="$1"
duration="$2"
[[ "$root" == /workspace/super-professeur-omega-gpu-* && "$duration" =~ ^[0-9]+$ ]]
(( duration >= 120 && duration <= 1440 ))
trap 'rc=$?; printf "%s\n" "$rc" > "$root/exit_code.tmp"; mv "$root/exit_code.tmp" "$root/exit_code"' EXIT
export HF_HOME=/workspace/super-professeur-cache
export PIP_CACHE_DIR=/workspace/pip-cache
export HF_HUB_ENABLE_HF_TRANSFER=0
export HF_HUB_DISABLE_TELEMETRY=1 HF_HUB_DISABLE_IMPLICIT_TOKEN=1 TOKENIZERS_PARALLELISM=false
export PYTHONUNBUFFERED=1
cd "$root/source"
timeout --signal=TERM --kill-after=10s "$duration" bash -c '
set -Eeuo pipefail
python -c "import torch; assert torch.cuda.is_available() and torch.cuda.is_bf16_supported(); print(torch.cuda.get_device_name(0))"
python -m pip install "transformers==4.48.3" "huggingface-hub==0.28.1" "safetensors==0.5.3" "accelerate==1.3.0"
python -c "from huggingface_hub import constants; assert not constants.HF_HUB_ENABLE_HF_TRANSFER; import transformers,accelerate,safetensors"
python -m super_professeur.logos_omega_gpu_diagnostic --confirm-evaluation --output "$1/output"
' _ "$root"
