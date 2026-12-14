#!/usr/bin/env bash
# Run only after dependencies and the pinned checkpoint have been prepared.
# This caps process runtime, NOT pod billing. Controller must stop the pod.
set -euo pipefail
umask 077
: "${RUN_DIR:?Set RUN_DIR to a new directory under /workspace}"
case "$RUN_DIR" in /workspace/*) ;; *) echo "Persistent path required" >&2; exit 2;; esac
mkdir -p "$RUN_DIR"
python - "$RUN_DIR" <<'PY'
import pathlib, sys, shutil, torch
p = pathlib.Path(sys.argv[1]).resolve()
if not p.is_relative_to(pathlib.Path("/workspace").resolve()) or p == pathlib.Path("/workspace"):
    raise SystemExit("Invalid output path")
if any(p.iterdir()):
    raise SystemExit("Refusing to overwrite run")
if not torch.cuda.is_available():
    raise SystemExit("CUDA not available")
x = torch.ones(4, device="cuda")
assert (x @ x).item() == 4
print(torch.cuda.get_device_name(0), torch.__version__, torch.version.cuda)
if shutil.disk_usage(p).free < 2 * 1024**3:
    raise SystemExit("Insufficient persistent disk")
PY
export HF_HOME=/workspace/super-professeur-cache
export HF_HUB_DISABLE_TELEMETRY=1
export HF_HUB_DISABLE_IMPLICIT_TOKEN=1
status=0
timeout --signal=TERM --kill-after=15s 15m python -u -m super_professeur.sapiens_training --device cuda --allow-download --output "$RUN_DIR" >"$RUN_DIR/train.log" 2>&1 || status=$?
printf '%s\n' "$status" >"$RUN_DIR/exit_code.tmp"
mv "$RUN_DIR/exit_code.tmp" "$RUN_DIR/exit_code"
exit "$status"
