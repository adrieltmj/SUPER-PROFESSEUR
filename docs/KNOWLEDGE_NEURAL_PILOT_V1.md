# Experimental knowledge LoRA pilot V1

Parent 31f739aee644c44c4d3b2aee77daefc78ba45956. Previous corpus software qualification: 541 tests, run 49100747760. This does not certify the scientific content.

Train a fresh adapter over pinned SmolLM2-135M-Instruct, NOT the production SAPIENS adapter. Frozen base, rank 8, one epoch, learning rate 0.0003, 392 examples (196 closed-book definitions and 196 two-document selection tasks), 98 planned optimizer steps. Stratified split by concept: 196 training, 27 validation, 27 test. Test concepts and reference passages excluded from training; selection distractors may be training documents. Evaluate both choice orders for each held-out concept. Recall uses a changed prompt on learned concepts and unseen test concepts. Lexical overlap is not scientific correctness. Synthetic in-repo holdout is not independent external evaluation. No automatic promotion, no change to existing SAPIENS release thresholds. Historical structural failure remains unresolved.

Run one bounded CPU job (55-minute maximum), no GPU, paid API, billing changes or permission changes. Existing GitHub runner minutes count toward the account's quota. No claim of completed training or improvement until the report is inspected. The checkpoint is always unqualified and must not be installed in the application.
