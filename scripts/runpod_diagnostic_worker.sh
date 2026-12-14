#!/usr/bin/env bash
set -Eeuo pipefail
umask 077
root="$1"
duration="$2"
adapter="$3"
python="$4"
offset="$5"
count="$6"
sha="$7"
[[ "$offset" =~ ^[0-9]+$ && "$count" =~ ^[0-9]+$ && "$sha" =~ ^[a-f0-9]{64}$ ]]
[[ "$root" =~ ^/workspace/super-professeur-diagnostic-[a-f0-9]{32}$ && "$duration" =~ ^[0-9]+$ ]]
(( duration >= 120 && duration <= 1200 ))
[[ "$adapter" == /workspace/super-professeur-omega-lora-api-03/output/adapter-step-144 ]]
trap 'rc=$?; printf "%s\n" "$rc" > "$root/exit_code.tmp"; mv "$root/exit_code.tmp" "$root/exit_code"' EXIT
export HF_HOME=/workspace/super-professeur-cache
export PIP_CACHE_DIR=/workspace/pip-cache
export HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 HF_HUB_ENABLE_HF_TRANSFER=0
export HF_HUB_DISABLE_IMPLICIT_TOKEN=1 HF_HUB_DISABLE_TELEMETRY=1 TOKENIZERS_PARALLELISM=false
export LOGOS_V3_G6_CONFIRM=1 LOGOS_V3_G6_ADAPTER="$adapter" PYTHONUNBUFFERED=1
cd "$root/source"
timeout --signal=TERM --kill-after=10s "$duration" bash -c '
set -Eeuo pipefail
root="$1"; python="$2"; offset="$3"; count="$4"; sha="$5"
echo "Checking existing CUDA runtime"
"$python" -c "import torch; assert torch.cuda.is_available() and torch.cuda.device_count()==1 and torch.cuda.is_bf16_supported(); print(torch.__version__,torch.cuda.get_device_name(0))"
echo "Checking pinned local adapter"
test -f "$LOGOS_V3_G6_ADAPTER/manifest.json"
echo "Preparing isolated Python environment"
"$python" -m venv --system-site-packages "$root/venv"
venv="$root/venv/bin/python"
torch_version=$("$python" -c "import torch; print(torch.__version__)")
printf "torch==%s\n" "$torch_version" > "$root/constraints.txt"
"$venv" -m pip --isolated --disable-pip-version-check install --no-input --index-url https://pypi.org/simple --cache-dir /workspace/pip-cache --constraint "$root/constraints.txt" "transformers==4.48.3" "huggingface-hub==0.28.1" "safetensors==0.5.3" "accelerate==1.3.0" "peft==0.14.0" "fastapi==0.115.12" "httpx==0.28.1" "pytest==8.3.5"
echo "Checking inference dependencies"
"$venv" -c "import pytest,fastapi,httpx,torch,transformers,peft,accelerate; assert torch.cuda.is_available(); print(torch.__version__,transformers.__version__,peft.__version__)"
echo "Preparing fixed diagnostic questions"
"$venv" -m super_professeur.logos_omega_internal_diagnostic --output "$root/questions"
echo "Running bounded internal diagnostic"
"$venv" -m super_professeur.logos_omega_gpu_exam --questions "$root/questions/inference.json" --questions-sha256 "$sha" --adapter "$LOGOS_V3_G6_ADAPTER" --adapter-manifest-sha256 81b1b1bc3cedf9b34f20429a2b2b76e24132a963586d41786b1a8193780f97c5 --adapter-parameter-sha256 55244418a8a5141679151d0c6785d7dae38ab476b769157976a7a5e6cfe6b7e8 --output "$root/result" --offset "$offset" --count "$count" --internal-diagnostic --confirm-evaluation
' _ "$root" "$python" "$offset" "$count" "$sha"
