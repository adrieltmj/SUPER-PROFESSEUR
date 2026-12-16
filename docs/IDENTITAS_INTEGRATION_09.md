# IDENTITAS INTEGRATION 09 — OMEGA SCIENTIFIC EXPERIENCE
Local responsive web workspace at /identitas, wired into create_app.
Existing account login, token held in page memory, three bounded offline
tools, JSON editor and explicit prepare/confirm. Results are displayed as
text, not injected HTML. CSP pins the inline script hash. API reuses the
existing authentication and rate-limit dependencies. Server-generated
one-use random confirmation expires after 300 seconds and is bound to
the authenticated owner and prepared proposal. At most one running
scientific call per router instance, up to 100 owner sessions. TITAN
quotas and consumed proposal hashes remain per process; restart or multiple
workers can reset or multiply them. No persistent quota or hard timeout.
Local pytest: 292 passed in 0.81s (8 new HTTP tests, 284 prior tests).
Tests use a minimal FastAPI app, fake authentication and injected resource
snapshot. Main registration added against pinned source, but full app startup,
real login, actual hardware detection, browser rendering and accessibility
not yet validated. No APK, native UI, compilation, model invocation,
training, RunPod or GitHub Actions. Local development only.
