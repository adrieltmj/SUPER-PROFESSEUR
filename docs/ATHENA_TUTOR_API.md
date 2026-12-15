# Tutor API

Six authenticated routes under /v3/athena/tutor: GET /plan, POST /explain, POST /table, GET /document, POST /speech and POST /transcript. Optional model use is disabled by default. Speech output is text for a future device speech engine; transcripts require explicit confirmation. Document cards are owner-scoped. No audio, OCR, UI renderer or final app build in this change.
