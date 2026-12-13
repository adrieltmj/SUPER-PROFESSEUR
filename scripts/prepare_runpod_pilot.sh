#!/usr/bin/env bash
# Run only inside a pod whose provider-side stop deadline is already verified.
# Never starts a Pod, never embeds API credentials, never extends the lease.
set -euo pipefail
umask 077
: "${PILOT_COMMIT:?Use exact CI-approved commit SHA}"
: "${RUN_DIR:?Set a unique persistent run directory}"
[[ "$PILOT_COMMIT" =~ ^[0-9a-f]{40}$ ]] || exit 2
case "$RUN_DIR" in /workspace/*) ;; *) exit 2;; esac
export HF_HOME=/workspace/super-professeur-cache
export PIP_CACHE_DIR=/workspace/pip-cache
export HF_HUB_DISABLE_TELEMETRY=1
export HF_HUB_DISABLE_IMPLICIT_TOKEN=1
export PYTHONUNBUFFERED=1
# Prepare in a separate directory so runpod_pilot.sh can enforce a fresh output.
base=/workspace/super-professeur-pilot
mkdir -p "$base"
exec 9>"$base/lock"
flock -n 9 || { echo "Another pilot owns the lock" >&2; exit 3; }
checkout="$base/$PILOT_COMMIT"
if [[ ! -d "$checkout/.git" ]]; then
    git clone --no-checkout https://github.com/adrieltmj/SUPER-PROFESSEUR.git "$checkout"
fi
cd "$checkout"
git fetch --no-tags origin "$PILOT_COMMIT"
git checkout --detach "$PILOT_COMMIT"
test "$(git rev-parse HEAD)" = "$PILOT_COMMIT"
test -z "$(git status --porcelain --untracked-files=no)"
python -c 'import torch; assert torch.cuda.is_available(); print(torch.cuda.get_device_name(0))'
# Reuse image torch, no reinstall of large CUDA wheels.
python -m pip install -e '.[test]' 'transformers>=4.48,<5' 'huggingface-hub>=0.28,<1' safetensors
python -m pytest -q tests/test_training.py tests/test_training_device.py tests/test_runpod_guard.py
python - <<'PY'
from super_professeur.sapiens_training import MODEL, REVISION, CORPUS
from super_professeur.sapiens_curriculum import generate, validate
from huggingface_hub import snapshot_download
assert validate(generate())["corpus_sha256"] == CORPUS
snapshot_download(MODEL, revision=REVISION, allow_patterns=["*.json", "*.safetensors", "merges.txt", "vocab.json", "*.model", "*.jinja"])
PY
bash scripts/runpod_pilot.sh
