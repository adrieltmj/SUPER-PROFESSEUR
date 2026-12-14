#!/usr/bin/env bash
set -Eeuo pipefail
umask 077
root="$1"
duration="$2"
adapter="$3"
python="$4"
fresh="${5:-cached}"
[[ "$fresh" == cached || ( "$fresh" == fresh && "$adapter" == "$root/adapter" ) ]]
export LOGOS_RESTORE_CACHE_MODE="$fresh"
[[ "$root" =~ ^/workspace/super-professeur-g6-[a-f0-9]{32}$ && "$duration" =~ ^[0-9]+$ ]]
(( duration >= 120 && duration <= 1200 ))
[[ "$adapter" == /workspace/super-professeur-omega-lora-api-03/output/adapter-step-144 || "$adapter" == "$root/adapter" ]]
trap 'rc=$?; printf "%s\n" "$rc" > "$root/exit_code.tmp"; mv "$root/exit_code.tmp" "$root/exit_code"' EXIT
export HF_HOME=/workspace/super-professeur-cache
export PIP_CACHE_DIR=/workspace/pip-cache
export HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 HF_HUB_ENABLE_HF_TRANSFER=0
export HF_HUB_DISABLE_IMPLICIT_TOKEN=1 HF_HUB_DISABLE_TELEMETRY=1 TOKENIZERS_PARALLELISM=false
export LOGOS_V3_G6_CONFIRM=1 LOGOS_V3_G6_ADAPTER="$adapter" PYTHONUNBUFFERED=1
cd "$root/source"
timeout --signal=TERM --kill-after=10s "$duration" bash -c '
set -Eeuo pipefail
root="$1"; python="$2"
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
if [[ "$LOGOS_RESTORE_CACHE_MODE" == fresh ]]; then
    echo "Downloading exact public base revision into temporary cache"
    HF_HUB_OFFLINE=0 TRANSFORMERS_OFFLINE=0 "$venv" -c "from huggingface_hub import snapshot_download; snapshot_download(repo_id=\"Qwen/Qwen2.5-7B-Instruct\",revision=\"a09a35458c702b33eeacc393d103063234e8bc28\",token=False,allow_patterns=[\"*.safetensors\",\"*.json\",\"*.txt\",\"*.model\",\"LICENSE\",\"NOTICE\",\"README.md\"],max_workers=4)"
fi
echo "Running pinned real V3 integration test"
"$venv" -m pytest -q tests/test_logos_v3_provider.py -k real_v3_teaching_service_opt_in --junitxml "$root/result.xml"
' _ "$root" "$python"
