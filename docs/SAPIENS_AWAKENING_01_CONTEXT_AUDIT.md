# SAPIENS AWAKENING 01 — Context memory audit
Parent 71816d60ed805f7f9dc58674cfe2daaa8b9abf31. Original Context and ContextResults matched pinned Git
blob hashes before editing. Baseline isolated suite: 557 passed in 4.64s.
Twelve additional tests: 7 failed, 5 passed before correction (0.35s).
Changing topic/domain now invalidates the previous numeric result within
the same SQLite BEGIN IMMEDIATE transaction. A reserved empty value
represents invalidated state, with increasing revision, even if no
previous result existed. No table layout change. Identical topic/domain
preserves current state. Revision checks reject bool, float and negative
values. Context initialization ensures the result table exists.
Owner isolation, cascading deletion and four simultaneous writes with
one expected revision were tested on temporary SQLite databases.
Final isolated combined suite: 569 passed in 4.75s.
No full checkout, full API startup or all legacy tests; no historical
migration/rollback exercise, production concurrency stress test or
semantic long-term memory qualification. Already stale results created
before this patch cannot be identified retrospectively from the schema.
Older code would not interpret empty tombstones as None.
No model invocation, training, compilation, Actions or RunPod activation.
