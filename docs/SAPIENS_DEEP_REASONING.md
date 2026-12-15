# Phase 12 — structured reasoning curriculum

Four domains, eight bounded families, 256 training, 64 validation and 64 transfer examples in French and English. Existing exact linear proof checker, structural propositional rules and dual truth-table check, polynomial counterexamples, and finite Boolean causal models. The grader checks submitted certificates rather than matching the canonical proof text; alternate valid witnesses can pass. It does not certify mathematical proofs in general, induction, empirical causation, creativity or scientific discovery. The causal model is supplied, not discovered. Logical variable renaming and numeric variants are limited synthetic diversity. Transfer families differ but are not an independent benchmark.

    python -m super_professeur.sapiens_deep_curriculum export /workspace/deep-v1
    python -m super_professeur.sapiens_deep_curriculum grade transfer outputs.json

Output array records contain id and answer objects following each task's schema. Exact IDs, bounded outputs and separate evaluation keys. No private/external data, no execution of generated code. No training or automatic promotion. Existing GPU runner still uses the initial arithmetic corpus; unified training and independent evaluation remain open.
