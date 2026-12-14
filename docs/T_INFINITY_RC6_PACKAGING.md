# RC6 — portable packaging

Scope: Python wheel and source distribution, not an APK/AAB, MSI/EXE, AppImage/DEB or APP/DMG. The project currently exposes a local Python browser atelier. The added console script invokes the guarded offline launcher, not a public web service. No model download or GPU requirement.

The RC6 workflow builds both Python distributions, checks selected required modules, rejects common model/database suffixes, records artifact sizes and SHA-256, installs the built wheel into a fresh virtual environment, runs pip check and invokes preflight from outside the checkout. Artifact upload is conditional on successful checks. The manifest identifies the workflow checkout SHA (on pull requests this may be the synthetic merge revision); it is unsigned. The wheel still requires Python 3.11+ and resolved runtime dependencies. The source distribution is not a self-contained installer. Suffix checks are not a complete secrets audit.

## Local candidate build

```sh
python -m pip install build
python -m build
```

Install the resulting wheel in an isolated environment, run `super-professeur` for preflight, and use `super-professeur --serve` to start the local browser atelier. Open the exact loopback URL printed by the launcher. The existing Docker target is a different service and is not a substitute for this package.

## Native distribution requirements

| Platform | Further implementation required |
|---|---|
| Android APK/AAB | Android host activity, compatible embedded Python/native libraries or a different supported runtime, lifecycle and permissions, signing and tablet installation tests |
| Windows EXE/MSI | Bundled runtime, installer and uninstaller, clean-machine tests, code signing |
| Linux AppImage/DEB | Bundled or declared runtime, target ABI/dependency checks, desktop integration, installation and removal tests |
| macOS APP/DMG | Bundled runtime, Apple Silicon/Intel target verification, signing/notarization and installation tests |

These native build targets are not delivered by RC6. The new workflow has not yet demonstrated a reproducible dependency lock, native installer, signature, external security review or successful artifact build until results are retrieved. No release, tag, merge or publication is requested by this workflow.
