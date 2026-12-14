# T. INFINITY 198 — portable atelier validation

Scope: offline local browser atelier, not a native application, installer or public service.
The launcher does not download dependencies or models. Install Python 3.11+ and project dependencies before going offline. On Android, a compatible Python environment such as Termux is required; availability of the required Python wheels/build dependencies must be verified on the target device.

## Common commands

From a checkout of this branch, after dependency installation:

```sh
python -m super_professeur.professor_infinity_platform
python -m pytest -q tests/test_professor_infinity_platform.py
python -m super_professeur.professor_infinity_platform --serve --port 8000
```

Open http://127.0.0.1:8000/workspace on the same device. Use Ctrl+C to stop the server. The preflight without --serve does not listen on a port. The launcher binds IPv4 loopback only, disables proxy headers and reload, and enables offline mode. Loopback is not authentication against other local software; do not expose this prototype to the internet or use it for sensitive information on a shared machine.

## Qualification matrix

| Target | Candidate environment | Evidence still required |
|---|---|---|
| Windows | Python 3.11+ / PowerShell | Native dependency install, full CPU tests, loopback launch and browser checks |
| Linux | Python 3.11+ / terminal | Same checks, container quotas and memory pressure |
| macOS | Python 3.11+ / terminal | Same checks, Apple Silicon and Intel separately where available |
| Android | compatible Python 3.11+ environment / browser | Actual tablet install, memory limits, touch interaction, restart, background process behavior |

For each target, record OS version, architecture, Python version, commit SHA, test output, browser/version and the smoke results. Check calculation, offline bibliography refusal, 3D interaction, export/restore and stop/restart. Never report an emulated platform classification as native device evidence.

Tests in this branch simulate platform identifiers and exercise the real in-process API. No platform has been qualified by these tests until actual execution results are collected. No APK, Windows installer, Linux package or macOS app is produced in this chantier. No GPU or training modification.
