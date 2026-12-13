# Knowledge Intelligence VIII — external evaluation protocol

VII passed run 49105279036: 606 passed, one skipped, one warning, all four jobs successful, browser smoke at desktop/tablet/mobile.

This final development stage adds a two-stage local evaluator. It does NOT supply an independently authored benchmark, verify blindness, or establish factual correctness. The external evaluator prepares a JSON answer key with suite and answers (each id and acceptable concept-ID list; empty for no answer). Run:

    python -m super_professeur.knowledge_external commit-key answers.json

The evaluator places that digest in a separate question sheet with suite, declared_author, answer_key_sha256 and questions (id and query only). Keep answers outside the prediction environment. Freeze the source commit and question sheet before predictions. Run on the same commit:

    python -m super_professeur.knowledge_external predict questions.json --output predictions.json

Optional frozen E5 hybrid test: append --semantic --allow-download, or omit download permission to use a locally cached immutable model. No paid API or new training. Lexical mode compares original scoring with V2.1; semantic mode compares V2.1 with hybrid. Give the prediction file to the independent evaluator, who preserves its digest and reveals the previously committed key:

    python -m super_professeur.knowledge_external score questions.json answers.json predictions.json --predictions-sha256 FROZEN_DIGEST --output report.json

The score command checks the key commitment, corpus and implementation fingerprint, prediction ID order and eligible sources. It reports per-case top1/top3, abstention and lost baseline successes. Proposed protocol gate requires at least 54 positive and 27 negative cases, all corpus disciplines represented, no lost baseline top1, top1 gain, no top3 or abstention regression, and at least 75 percent top1 and negative abstention. These are new protocol design choices, not previous externally agreed thresholds. They do not replace any existing SAPIENS gates. No automatic promotion, no independent provenance or blindness claims. Hashes are integrity checks, not signatures or trusted timestamps. Operator must arrange independent authorship, secret key custody, and immutable predictions. An actual independent suite remains missing. Unit tests use a tiny explicitly internal fixture and verify rejection of corrupted commitments, mislabeled questions and stale snapshots. No production API routing.

The eight development modules are now present on the experimental branch, subject to the latest CI. This is not an eight-stage independently qualified system.

Audit: the predict command now prints the canonical prediction digest. The evaluator must retain this digest independently before revealing the key; score requires it and refuses substitutions, including otherwise valid concept IDs. The digest must not be recomputed from a modified prediction file after key disclosure. This is not a cryptographic signature or proof of independent custody. JSON input rejects duplicate keys and nonfinite constants.
