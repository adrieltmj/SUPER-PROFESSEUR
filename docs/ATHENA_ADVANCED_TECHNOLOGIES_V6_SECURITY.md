# ATHENA V6.1 — Protected technology progress (opt-in)

Adds a separate backend for new ADRIEL / SUPER PROFESSEUR technology learning sessions. The original V6 API, files, science tables and legacy data remain unchanged. No existing plaintext data is migrated implicitly; the new backend must be chosen explicitly.

## Implemented controls

- A dedicated POSIX local directory restricted to its owner (created at 0700) and exclusively created database (0600). Owner, type, link count and group/other permissions are checked on connection. Symlinks to the private directory or database and hard-linked database files are rejected. Existing permissive files are rejected rather than automatically rewritten. The caller must use a trusted parent directory and a filesystem that enforces permissions.
- AES-256-GCM authenticated encryption of the serialized learning record, including responses, outcomes and event history. A random database salt and HKDF-SHA256 derive separate encryption, V6 replay and checkpoint keys from a caller-provided, persistent, randomly generated 32-byte secret. Each write draws a fresh random 96-bit nonce. The database identifier, row identifier, local profile and last-update time are bound as associated data. The backend rejects mismatched or unknown store metadata, a different key, and unauthenticated records. SQLite metadata, pseudonymous profile, session identifiers, update times, sizes and record count are not encrypted.
- Verified replay through the original V6 logic. Writes use an immediate SQLite transaction and reject stale revisions.
- Exact external checkpoint consistency on start/resume/update and explicit listing. The checkpoint contains identifiers, revision, and keyed record/checkpoint tags, not learner answers. Resume and update require the currently trusted checkpoint. An older database or a deleted session will fail verification when the caller supplies the latest checkpoint.

## Required application integration and limitations

The application must keep the root key private, persistent, and outside the database, and store each successfully returned latest checkpoint in independently durable, rollback-resistant storage. The backend does not provide that storage, authenticate the learner, verify platform security, encrypt legacy plaintext files, or claim resistance to an attacker controlling the executing account/key. An old authentic checkpoint restored together with its matching database is accepted. Listing verifies the sessions explicitly supplied by the caller, not the completeness of the database.

DB commit precedes return of the next checkpoint. If a crash occurs after DB commit but before the external checkpoint is durably updated, strict verification refuses the newer database with the older checkpoint; supervised recovery is required. There is intentionally no automatic checkpoint reset or insecure fallback. Do not erase original backups or key material. The file permissions are POSIX-specific; Windows and Android shared/external storage have not been qualified. On Android, a private application/Termux filesystem and working cryptography installation must be verified. This is not a substitute for an independent security review. No real learner data was accessed in development.

The cipher and KDF use the maintained cryptography package (version 50.0.0 tested locally); optional dependency: requirements-athena-protected.txt. The package's AES-GCM guidance requires non-repeating nonces for a key. Random 96-bit nonces provide probabilistic uniqueness; the backend is a bounded local learning store, not a high-volume encryption service. See:
- https://cryptography.io/en/latest/hazmat/primitives/aead/
- https://cryptography.io/en/stable/hazmat/primitives/key-derivation-functions/

## API example

The caller must supply `secret_key` obtained from its protected key store and provide an independent durable checkpoint mechanism before using actual learner data.

```python
from tools.athena_technology_protected import ProtectedTechnologyProgressStore
store = ProtectedTechnologyProgressStore("private-athena", secret_key)
state = store.start("learner_01", "computing", seed=2)
# Persist state["checkpoint"] in independent trusted storage before proceeding.
state = store.act("learner_01", state["session_id"], state["revision"],
                  "attempt", state["question"]["id"], "16", "bits",
                  checkpoint=state["checkpoint"])
# Replace the externally held checkpoint durably after the successful commit.
# On reopening, use the checkpoint loaded from trusted storage, not from SQLite.
resumed = store.resume("learner_01", state["session_id"], checkpoint=state["checkpoint"])
assert resumed["phase"] == "transfer"
```

## Validation

11 native protected-backend unittest methods passed, including six complete discipline paths (72 committed learning actions, reopened and verified after each action), altered ciphertext/nonce/metadata, incorrect key, stale/altered/missing checkpoint, rollback and deletion detection with latest checkpoint, explicit matching-pair rollback limitation, Unix mode verification, symlink/hardlink refusal, concurrent update conflict, database substitution, and legacy preservation. No third-party security audit, OS cross-platform qualification, or complete repository CI.

All 27 existing V4–V6 native unittest methods passed again. The previous 259 V1–V3 parameterized cases passed via the documented temporary standard-library pytest adapter; the actual pytest package is not installed. No RunPod, neural training, paid diagnostics or application compilation.

```sh
PYTHONPATH=tools:. python -m unittest discover -s tests -p 'test_athena_technology_v[456]*.py' -v
```

Next: V7 scheduled practice and delayed recall. Before real private learner data, integrate persistent platform key management and independent checkpoint storage/recovery, and validate on target OS.
