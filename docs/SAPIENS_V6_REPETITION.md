# SAPIENS V6 — stage 04: conditional repetition and contrasts
The V5 failure motivates contrasting nearby tasks, not a blanket penalty
against repeated expressions. Generate at most one rejected completion per
canonical V6 method: first try a related problem's expression, then a small
set of common formulas. Require an executable grounded expression whose
exact arithmetic result differs from the trusted target. Never reject an
alternative solely for being syntactically different or repeated. A rejected
completion contains its own computed (but task-incorrect) result.
The audit checks provenance, positive targets and wrong negative results.
The observation report compares expected and observed formula frequencies,
counts numerically wrong repeated formulas and records distinct-method
group collapse. It uses canonical training observations only, not heldout
questions. Formula strings are a diagnostic proxy, not semantic equivalence.
Pair count and token budget must be checked before integration. No training,
inference, automatic penalty, or demonstrated improvement in generalization.
