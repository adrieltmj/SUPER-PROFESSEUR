# V7 corrective stage 04 — CALCULATION ACCURACY
Offline preparation only. 192 synthetic bilingual examples, 144 train and 48 feedback,
48 disjoint groups. Each problem pairs direct computation with a proposed wrong answer.
The expression is supplied, so this isolates arithmetic rather than semantic reasoning.
Bounded AST evaluation uses exact rational arithmetic and returns an operation trace.
No arbitrary Python evaluation, unknown references, division by zero, or unsupported
operators. Standalone local pytest: 27 passed. Full repository CI and neural inference
were not run. The new corpus uses six shared templates, not independent qualification.
Tokenizer checks, cross-corpus leakage analysis, integration and neural validation
remain pending. No workflow, model loading, training, or release promotion.
