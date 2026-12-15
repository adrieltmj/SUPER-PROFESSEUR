# V3 experimental assessment — stage 06
Stage 05 Foundation run 49598893316 passed. A new deterministic suite adds
48 questions in 16 complete context groups (journey, meter readings, unit
price, net flow), bilingual, distinct numerical range, independent rational
oracles, and no exact overlap with existing training/evaluation questions.
This is public synthetic evidence, not genuinely independent evaluation.
Each adapter is assessed on the same 348 cases: 48 final validation, 48
transfer, 48 fresh, 72 robustness, 72 retention, 60 multidisciplinary.
Development cases are excluded. The intended comparison uses three distinct
states: saved V2 baseline, V3 arithmetic, V3 after mixed continuation.
Raw observations are regraded against canonical references and identity
commitments. Required thresholds: 75% in each grouped suite and each
language, 12/16 complete groups; robust 18/24 groups and 75% variants and
languages; retention gate against both previous states; direct 80% each
domain and no critical failures. Strict transfer and fresh gains over V2,
and no previously correct case lost (indexed and direct). This is strict
and may reject a partially improved model. No promotion/release.
The collection method is implemented; a staged execution workflow and
runtime/compute verification are still required before neural training.
1044 total evaluation generations across three states, separate from
development diagnostics. No run or hardware activation in this commit.
