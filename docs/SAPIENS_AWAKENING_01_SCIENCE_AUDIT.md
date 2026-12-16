# SAPIENS AWAKENING 01 — Scientific metadata regression audit
Continuation of partial repository qualification. The four additional
source files science.py, knowledge.py, math_tools.py and crossref.py were
reconstructed locally and matched their pinned Git blobs before editing.
The prior isolated 456 tests passed again in 2.47s. Eleven additional
tests use a synthetic Crossref transport and real SQLite storage with
PROMETHEUS, ALEXANDRIA and METACOGNITION. Before fixes: 8 failed, 3 passed.
Publication now requires string DOI, title and kind; Crossref requires
the expected title list and publication-date container shapes. This
prevents truncation of a string title and acceptance of malformed types.
Final combined isolated test run: 467 passed in 2.31s.
33 source files and 29 test files present locally, not the full repository.
No live Crossref access; no test of the full application's startup.
The full private archive is not available through the installed GitHub
text-fetch interface. Full qualification remains incomplete. No inference,
training, compilation, RunPod, or GitHub Actions requested.
