# SAPIENS AWAKENING 01 — Causal reasoning audit
Parent e3ec0d48497a31203b47f922b41c638deee6c210. The original sapiens_causal.py was reconstructed locally
and matched its pinned Git blob 955b5cb596f042298c5c46c27406f019d355be03.
Previous isolated suite: 587 passed in 5.03s.
Fifteen new tests: 6 failed, 9 passed before correction (0.11s).
Structural equations are deep-copied after bounded validation and ordering
to prevent later mutation of caller-supplied input containers. Outcome
and treatment names are validated before dictionary membership or creation.
This is defensive copying, not an immutable model object or thread-safe
constructor. Tests cover confounding, direct causal effect, hypotheses with
identical observational distributions, distinguishing interventions,
counterfactual evidence, impossible evidence and malformed names.
Final isolated combined suite: 602 passed in 4.93s.
Only supplied finite Boolean structural models with independent noise are
tested. No empirical causal discovery or scientific peer review. The
propositional proof module was inspected, not modified or newly tested.
Full checkout, legacy suite, application startup and neural qualification
remain pending. No model inference, training, application compilation,
new GitHub Actions or RunPod activation.
