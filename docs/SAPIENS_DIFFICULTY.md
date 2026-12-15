# SAPIENS V3 difficulty progression (stage 03)
Previous stage Foundation run 49596647358 passed; the numerical Torch
tests may be skipped in environments without Torch. No model training
is claimed. The optional curriculum schedule partitions the 576 canonical
training examples across three phases without repeats or evaluation data.
Difficulty is a heuristic: operator count and unused explicit quantities,
not measured learner difficulty. Fundamental cases are emphasized early,
advanced cases late, with all tiers present in every phase. Phase boundaries
are aligned to batch size four. The seed and ordered IDs are committed in the
manifest; phase counts, language and family counts are recorded. Ordinary
training retains its shuffled order unless explicitly opted in. Method
learning can use the same schedule, enabling future controlled comparisons.
This is fixed progression, not adaptive mastery-based learning. No extra
optimizer steps, model download, GPU session or deployment in this change.
