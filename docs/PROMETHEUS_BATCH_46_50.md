# Phases 46–50

46: one authenticated local search across five DOI providers and two native-ID providers. No new provider connector or DOI/native reconciliation.
47: discover() requires explicit network permission and operator-provided public query and up to three providers, ten results per provider and one automatic title-term follow-up. Maximum four acquisitions, up to eight HTTP requests. No daemon or unrestricted search. No arbitrary URL. Existing scheduler unchanged.
48: extract explicit section headings with exact source offsets, attribution and document hashes; up to 30 excerpts. No generated summary or scientific validation.
49: LocalEncoder uses a trusted local transformer directory, safetensors and offline loading. Dense cosine ranks up to 128 private passages, batches of eight. Python interface only; temporary in-memory embeddings, no bundled model, no persistent index. Real inference not tested; tests inject fake vectors.
50: bounded private DOI-mention graph with exact evidence and unresolved DOI nodes; links are candidates, not verified citations or causal claims.

New authenticated routes GET /v3/literature/federated/search, GET /v3/research/documents/sections, GET /v3/research/documents/citation-graph. No public neural endpoint, automatic training, independently validated claims, live external API test, paid GPU use or app compilation.
