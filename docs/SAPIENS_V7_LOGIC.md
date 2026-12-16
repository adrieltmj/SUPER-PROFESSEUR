# V7 corrective stage 03 — LOGICAL REASONING
Isolated operation selection with explicitly named roles, not end-to-end reasoning.
192 synthetic bilingual examples across six families, 48 groups, 144 training
and 48 feedback cases. Each group pairs languages and reversed label ordering.
A bounded AST parser checks syntax, quantity references and operation structure
without evaluating model-supplied code. Commutative child swaps for + and *
are accepted; general algebraic equivalence, semantic correctness, arithmetic
execution and transfer to independent scenarios are not established.
Standalone local tests: 19 passed. Full repository CI, cross-corpus leakage
checks, tokenizer validation and trainer integration remain pending.
No inference, optimizer, training, qualification or workflow is introduced.
