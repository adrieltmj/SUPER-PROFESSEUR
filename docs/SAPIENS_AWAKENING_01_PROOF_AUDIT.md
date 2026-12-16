# SAPIENS AWAKENING 01 — Propositional proof audit
Parent 2b9fa0d3b9ad00e8926c41f5d72643d6f4816cd5. Reconstructed original sapiens_proofs.py matched pinned
blob 5c4369568abb5591b4460617f4e20e18f071a944.
Baseline isolated suite: 602 passed in 5.19s.
New regression tests before correction: 4 failed, 10 passed in 0.15s.
Consistency only requires satisfiability, not entailment of a tautology.
Use a single existing variable as the auxiliary conclusion, preserving
the shared 128-node bound for up to 127 premise nodes. Recompute this
variable for each candidate contradiction core. The proof trace now
records reference indices for each step.
Tests cover the boundary, deletion-minimal contradiction core, all six
supported rules, invalid converse inference, incomplete proof, invalid
forward reference and reproducible multistep reference trace.
New tests: 14 passed in 0.06s. Combined isolated suite: 616 passed in
5.02s. Not the complete repository, API startup or legacy test suite.
Bounded propositional checking only, not automatic theorem discovery,
first-order logic, general mathematics or scientific peer review.
No model invocation, training, application compilation, Actions or RunPod.
