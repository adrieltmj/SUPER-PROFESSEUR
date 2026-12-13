# V0.27 structural diagnostic — 2026-12-13

Run 49095085173, commit 35f2d427a23e9e9e6248851ebc1fb67069a0cd37.
Artifact 16667944651. Twenty paired development problems, one per family/language.

| Split | Direct | Hybrid | Hybrid candidates |
|---|---:|---:|---:|
| Validation | 8/12 | 7/12 | 12/12 |
| Transfer | 1/4 | 0/4 | 3/4 |
| Structural | 0/4 | 0/4 | 4/4 |

Two correct direct outputs were lost by the hybrid search: one inventory and one rate-then-add case. No new correct outputs were obtained.
The structural diagnostic ran successfully but does not establish intellectual improvement or external validation.

V0.28 experiments with syntax-preserving canonical expressions and a question-conditioned likelihood minus 0.5 times a neutral-context likelihood. The weight and margin (0.05) are fixed experimental choices, not learned correctness probabilities. Same twenty development rows, no retraining and no promotion. All previous gates remain in place. Evaluate before further claims.
