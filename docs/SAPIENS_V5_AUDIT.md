# V5 stage 08 — corpus integrity and frozen evaluation
Audit all 736 planned training examples, 368 fresh and 368 replay,
with 368 rows per language. Revalidate the canonical science and
generalization corpora and historical anchors. Simulate all 184
batches using correct and incorrect synthetic feedback; each row
must be used exactly once, two replay and two bilingual corrective
rows per batch. Freeze separate new synthetic development (56)
and final (84) examples spanning seven strata and two languages.
Development only is used for checkpoint selection. Exact normalized
prompt and group separation is checked; related mathematical
structures may still overlap semantically. These suites are not
independently authored. Run python -m super_professeur.sapiens_v5_audit
without loading a model. Tokenizer length, source weights, real
forward pass, genuine observations, optimizer integration and
tensor restoration still require preflight and runner validation.
No training or final qualification is authorized by this audit.
