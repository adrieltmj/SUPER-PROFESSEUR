# LOGOS-LINK v1 — Knowledge Transfer Protocol

A transport experiment for human-auditable machine-to-machine learning. No hidden language, autonomous execution, or model updates on receipt.

## Wire format
40-byte header: ASCII LL1 plus NUL, big-endian unsigned raw byte count (4 bytes), SHA-256 of canonical UTF-8 JSON (32 bytes). Remaining bytes are a single zlib stream. Maximum expanded data 1 MiB; up to 1,024 records per batch before deduplication. Canonical JSON uses sorted keys, compact separators and UTF-8. This version rejects malformed, oversized, trailing and duplicate records. The digest detects corruption; it is not authentication. Use an authenticated encrypted transport and authenticated provenance in any deployment.

Each record has exactly five string fields: k (kind), d (domain), t (text), s (claimed source), l (language). K knowledge, R rule, P proof, E exercise, C correction, H hypothesis, Q question, V verification report. K/P/V are claims, not proof of truth. Example: {"k":"R","d":"physics","t":"Ec = 0.5*m*v²","s":"original illustrative example","l":"fr"}.

The decoder outputs content IDs and quarantined records. Deduplication is exact, not semantic. No packet is automatically executed or eligible for training. A claimed source must be verified independently; never ingest private data or unlicensed material.

## Next gates
1. Human-readable review and independent source/answer verification; distinguish hypothesis from supported facts.
2. Persistent authenticated import, semantic deduplication and versioned review history.
3. Generate task-specific examples with separate evaluation splits; use retrieval first, then controlled fine-tuning on eligible data.
4. Measure wire bytes, latency, tokenizer counts, learning quality and total GPU cost against ordinary JSONL. Compression is lossless but does not inherently reduce model tokens or training time.
5. Optional acoustic adapter for offline devices; network transport is preferred on RunPod.
6. Optional teacher-student interface with authorized model APIs and verified examples. No access to ChatGPT's internal weights or logits is assumed. Do not treat model-generated answers as ground truth.

The prototype uses only the Python standard library and requires no GPU. No remote service or training has been launched.

## Offline teacher bridge
Run `python -m super_professeur.logos_export /path/to/new-directory` on CPU. Generates 192 training, 48 validation, 48 transfer examples across four arithmetic/physics topics and two languages. A final manifest marks a complete export and records both JSONL and wire hashes. The verifier admits only exact locally generated templates; validation and transfer are explicitly ineligible for training. The examples have disjoint parameter ranges but shared templates: this is a narrow controlled diagnostic, not evidence of broad generalization. No model weights are changed by export. RunPod ingestion, retrieval and actual fine-tuning remain separate integration gates.

## Adaptive teaching (phase 3)
`logos_adaptive.diagnose(predictions)` accepts a dictionary of development-probe IDs to short final answers, evaluates numeric equivalence exactly and reports correct, incorrect and missing counts per topic and language. `plan(predictions, budget=32)` chooses 8–192 distinct, verified training examples with a minimum of one per topic/language and extra coverage for errors and missing observations. Evaluation rows are never exported into the training plan; transfer IDs are rejected. Development validation is now used for lesson selection and must not be reported as an independent final test. The held-out transfer set still shares arithmetic templates, so additional independent benchmarks remain necessary. No inference, paid API, or training is performed by this selector. Compare equal-budget uniform and adaptive selection before claiming learning or cost improvements.

## Persistent memory (phase 4)
`logos_memory.Memory(path)` stores LOGOS records in a local SQLite file with exact content-ID deduplication and transactional writes, bounded to 20,000 records. `ingest(packet)` quarantines all new records; `admit_training_templates(packet)` admits only the deterministic training curriculum. Validation, transfer and arbitrary teacher claims cannot enter verified retrieval. `search(query,domain=None,language=None,limit=5)` returns up to 20 lexically ranked verified examples, rechecking stored integrity and the trusted curriculum. `stats()` reports the two states. Keep the database on persistent storage and back it up. This is local lexical retrieval, not yet semantic embeddings or inference integration. SQLite files require operator filesystem access controls; digests are not authentication. No paid service, GPU or external API is used.

## Response-based distillation compiler (phase 5)
`logos_distillation.prepare(tokenizer, predictions, examples=32, token_budget=16384, strategy="adaptive")` compiles verified training examples into causal-LM input IDs, completion-only supervision labels and attention masks. It rejects altered rows, evaluation data, overlong sequences and budgets exceeded. No silent truncation or automatic promotion. The default budget is 16,384 input tokens (including completion); per-sequence maximum 512; absolute batch limit 98,304. A uniform equal-example-count baseline uses the same curriculum and deterministic selection with no diagnostic weights. Compare actual input/supervised token counts, wall time and independent evaluation, not just example count, before claiming a saving. Current tests use a mock tokenizer; the target checkpoint tokenizer and actual neural training remain to be validated. Response-based supervised distillation does not transfer private teacher logits or model weights. This module performs no inference, API calls or optimizer steps.

## Bidirectional teaching exchange (phase 6)
`logos_exchange.make_request(predictions,budget=32)` creates eight Q records (one per topic/language), containing only aggregate development diagnostics and requested lesson counts. `answer_request(packet)` validates the schema and returns a bounded packet of exact trusted training templates plus the request SHA-256. `accept_response(request,response)` checks correlation and exact expected lessons against the locally retained request. Budgets are 8–192 exercises. No raw evaluation answers, held-out examples or arbitrary teacher responses enter the accepted lesson packet. The response hash correlates a reply but does not authenticate identity, prevent replay across sessions, or establish truth. This prototype is an offline deterministic exchange, not a live connection to ChatGPT. Authenticated transport, persistent session handling, integration with actual model inference and independently reviewed curriculum expansion remain future work. No inference, paid API calls or neural updates are performed.
