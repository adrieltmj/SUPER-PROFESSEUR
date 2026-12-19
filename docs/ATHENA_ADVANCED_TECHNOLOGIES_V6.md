# ATHENA ADVANCED TECHNOLOGIES V6

Additive local persistence for ADRIEL / SUPER PROFESSEUR, using the existing V5 TechnologyTutor unchanged. The dedicated SQLite table athena_technology_sessions_v1 can coexist with existing science sessions and reviews. No existing database table is migrated, deleted, or overwritten by this module.

## Capabilities

- Start, resume and list sessions under a caller-supplied pseudonymous local profile.
- Save each validated action in one SQLite transaction; reject stale revisions and invalid actions without modifying the stored session.
- Rebuild the tutor by replaying up to 48 bounded actions; verify the version, scope, timestamps, HMAC and final state digest. A changed replay state fails closed instead of silently migrating.
- Separate local profiles by explicit identifier and verify their stored scope.
- Recommend a review immediately after a failed progression condition, or 24 hours after successful practice and unassisted near-transfer. Recommendations are shown per session and per completed target; no cross-session consolidation or new review questions yet.
- List bounded pages of authenticated session summaries ordered by last event time and session identifier. Changing records between page requests may move results between pages.

The retry and advancement criteria are inherited from V5. The 24-hour reminder interval and pagination bounds are illustrative design decisions, not personalized timing validated by learning research. The application does not currently send reminders or measure delayed retention.

## Local privacy and integrity limits

The caller must keep the same randomly generated key of at least 32 bytes in protected local storage and restrict file access. The HMAC authenticates records against that key; it does not encrypt learner answers, authenticate the human learner, prevent a privileged key holder from changing data, or detect database rollback/deletion. Profile IDs are pseudonyms, not credentials. Clock values are caller/host supplied; a backward move within a session is rejected, but timing is not externally attested. Do not store secrets or sensitive personal information as exercise responses. No external service or actual model is used.

Example from repository root, with a preexisting protected local integrity key:

```python
from tools.athena_technology_progress import TechnologyProgressStore
# secret_key: persistent random bytes obtained from protected local configuration.
store = TechnologyProgressStore("athena-local.sqlite3", secret_key)
state = store.start("learner_01", "computing", seed=2)
state = store.act("learner_01", state["session_id"], state["revision"],
                  "attempt", state["question"]["id"], "16", "bits")
# Reopen the same database with the same key after closing the application.
resumed = store.resume("learner_01", state["session_id"])
assert resumed["phase"] == "transfer"
```

## Validation

- V6: 10 native unittest methods passed, including 47 explicit parameterized subtests; 18 complete six-level sessions with 216 successful saved actions, reopening and checking state equality after every action. They cover profile separation, pagination, malformed payloads, wrong keys, corrupted scope, replay mismatch, clock bounds, concurrent stale revision, assistance/skip outcomes, and the untouched legacy science tables (fixture).
- V4–V5: all 17 native unittest methods passed again, with their 338 previously documented subtests.
- V1–V3: all 259 cases passed again through a temporary standard-library adapter executing pytest parametrizations and expected exceptions, not native pytest. Earlier five test file hashes match their published blobs.
- Full CI, independent review, actual app integration, learner authentication, backup/rollback protection, retention testing and neural evaluation remain pending. No RunPod, training or application compilation.

```sh
PYTHONPATH=tools:. python -m unittest discover -s tests -p test_athena_technology_v6.py -v
```

Next proposed step: V7 scheduled technology review questions, bounded prompt diversity, and evaluation of delayed recall, without claiming certified retention.
