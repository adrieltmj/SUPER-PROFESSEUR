# IDENTITAS INTEGRATION 05 — PROMETHEUS EXPLORER
Local bibliographic review queue using the existing Science.search interface.
Rank up to 20 candidate records by title token overlap, deterministic DOI
tie-break, accent normalization, strict metadata schema and SHA-256 verification.
A checksum is not source authentication. Metadata does not verify scientific
claims; missing full text, retraction information, replication and literature
coverage are explicit. No automatic teaching, network or training.
19 new unit tests use a local fake Science.search interface; combined local
IDENTITAS suite: 236 passed in 0.54s. No live Crossref requests or full repository
integration tests. The existing operator-triggered acquisition remains unchanged.
Pending: actual SQLite Science integration test, full-text acquisition with
permissions, retraction checks, semantic retrieval, authenticated evidence and
API exposure. Source/test blob hashes checked before branch creation.
No GitHub Actions, compilation, neural training or RunPod activation.
