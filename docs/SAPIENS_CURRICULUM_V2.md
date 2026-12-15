# Corrective curriculum — V2
After the real V0.22 pilot missed the transfer threshold, add compositional
training rather than expose previous holdout answers. V2 preserves all 192
original training examples and adds 192 bilingual synthetic examples from
four new composition families, two phrasings each. A 48-case validation set
uses different wording and numeric ranges; a 48-case transfer set holds out
two new formula families. Every positive expression is checked against an
independent Fraction formula and the arithmetic verifier; negative expressions
must yield a different answer. All old evaluation questions are excluded.
These are public synthetic engineering diagnostics, not an independent test.
V2 training is opt-in via --curriculum-v2 (384 examples, 96 steps); the default
pilot remains unchanged. The V1 error replay is deliberately incompatible
until extended and verified. No run or GPU is launched by this change.
Do not directly compare V2 scores to V1 scores because both data and compute
differ. A compute-matched experiment with a frozen private benchmark is still
required. Original skills retention on fresh cases remains to be evaluated.
