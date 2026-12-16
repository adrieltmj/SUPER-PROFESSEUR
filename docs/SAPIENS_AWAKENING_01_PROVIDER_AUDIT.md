# SAPIENS AWAKENING 01 — Neural connector audit
Parent a2ff8519184256e4bb0dd9cd1d47eb2e5c433a14.
The two original source files matched pinned Git blob IDs before editing.
Baseline isolated local suite: 495 passed in 4.27s.
17 new tests: 8 failed and 9 passed before correction (3.19s).
Strict ModelRequest validation now rejects non-string instructions and
non-integer token counts (including booleans). Router rejects malformed
response text and provider identifiers before accepting a fallback result.
A nonblocking thread lock inside each LocalModel worker protects one
active transport per instance even if its asynchronous waiter is canceled.
The canceled worker may continue; the lock does not stop remote generation,
enforce a global quota across instances or terminate a hung transport.
No actual Ollama calls: tests inject synthetic transports and providers.
The cancellation test exercises a running worker and confirms that a
second transport cannot start before the first finishes.
Final combined isolated suite: 512 passed in 4.87s.
36 source files and 32 test files, not the full checkout or all existing
provider tests. Full application startup, live provider behavior, hardware
qualification and neural efficacy remain unverified.
No inference, training, compilation, RunPod or GitHub Actions requested.
