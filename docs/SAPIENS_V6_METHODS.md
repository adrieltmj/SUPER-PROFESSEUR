# SAPIENS V6 — stage 03: explicit method supervision
Generate 320 bilingual structured examples from the canonical V5 training
corpus only (160 per language). This is a new supervision format over existing
problems, not 320 independent new problems. Numeric physics tasks and the
four generalization families are covered. Each target contains an indexed
expression and its exact result; grounded references and unused quantities
are recorded separately. Exact arithmetic is checked against the source
oracle. The evaluator separates format, canonical method, numeric answer
and consistency. Equivalent alternative expressions can be rejected by
the deliberately strict method criterion. No proof of general semantic
understanding is implied. Unknown/YES/NO and dimension questions retain
their original format and are outside this stage's method corpus.
V5 development and final question/prompt overlap is checked. The final
suite is not evaluated or used as training. Token budget, integration into
the objective, actual training and independent quality validation remain
future gates. No model call, optimization or automatic promotion.
