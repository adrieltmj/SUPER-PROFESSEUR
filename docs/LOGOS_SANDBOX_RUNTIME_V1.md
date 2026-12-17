# LOGOS SANDBOX RUNTIME V1 — preflight and smoke plan

This is a rootless Podman preflight and fixed smoke-test command planner, NOT an executor or isolation proof. It requires Linux non-root, cgroup v2 CPU/memory/PID controllers, seccomp and AppArmor or SELinux, and an operator-approved digest-pinned locally cached image. Command options follow https://docs.podman.io/en/stable/markdown/podman-run.1.html. No candidate code, host bind mounts or automatic pulls are planned. The operator must independently audit the local Podman configuration, image and actual kernel enforcement. No evidence signing or release is permitted based on preflight or a /bin/true result alone.

Local CPU run: 45 passed in 0.08s (33 prior integration and execution policy tests, 12 runtime planner tests, mocked host records). Actual probe refused the root account; Podman and Docker binaries absent. No container started. A Linux namespace mount probe also failed. Real isolation, candidate executor, trusted test harness, output limits, durable evidence and cross-platform validation remain pending. No GPU or application compilation.

Reproduce: PYTHONPATH=tools python -m pytest -q tests/test_logos_code_integration.py tests/test_logos_code_execution_policy.py tests/test_logos_code_sandbox_runtime.py
Tested module Git blob 2cd5fc8516c9387034d941d1bcd8338ef99f65b6; tests blob 62a0096f306d08d2371a16b81f6035f0291d0e3f.
