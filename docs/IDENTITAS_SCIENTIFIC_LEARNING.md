# IDENTITAS 03 — Scientific learning journal
Offline prototype, complementary to Science and Knowledge, not a replacement.
Records hypotheses, supporting/refuting/inconclusive evidence references,
reviews bound to an evidence snapshot, and withdrawals. A new observation
invalidates the previous accepted status. SHA-256 chains events; export/replay
checks consistency, but a trusted external head is required to detect full
rewrites or truncation. Evidence digests and reviewer names are supplied by
callers, not authenticated, and no claim can be promoted to teaching as fact.
Bounded to 1000 events per in-memory journal. Persistent user-isolated storage,
actual artifact verification, authenticated review, retrieval and integration
with the existing Science/Knowledge API remain pending.
14 standalone local pytest tests passed (namespace package, 0.11 s).
No network calls by module, scheduling, training, automatic promotion or CI.
