# SAPIENS AWAKENING 01 — HTTP boundary audit
The main API previously checked Content-Length but not received ASGI body
bytes. New RequestBodyGuard rejects duplicate and malformed length headers,
oversized declarations and accumulated bodies, short/long bodies, and
disconnected clients before calling a route. POST/PUT/PATCH still require
Content-Length; other methods without it must have empty bodies. Invalid
framing now returns 400 rather than the former malformed-length 413.
Replays the bounded body once and preserves later receive behavior.
Configured default remains 16384 bytes. Early responses include no-store,
nosniff and DENY. This is an ASGI body guard, not a complete HTTP parser,
slow-client timeout, global concurrency/memory limit or proxy security audit.
14 new tests passed in 0.35s, including real FastAPI TestClient requests
on a minimal app. Combined local isolated suite: 481 passed in 3.13s.
The two new files were checked against local Git blob hashes.
main.py wiring was edited against pinned repository source but the full
application could not be started locally: complete checkout remains absent.
No full repository CI, model invocation, training, RunPod, compilation or
release. 34 module files and 30 test files in the local isolated suite.
