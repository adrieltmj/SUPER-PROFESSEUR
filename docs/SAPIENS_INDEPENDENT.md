# SAPIENS V0.25 — blind external evaluation protocol

An independent evaluator must author fresh, non-public tasks, keep the
answer key off the model host, and publish the SHA-256 commitment before
collection. Use the canonical JSON digest function from sapiens_independent.
Prompts are a JSON array of {id, domain, prompt}; domains are math, logic,
science, pedagogy and uncertainty. The key is an object mapping each ID to
{kind: "exact" or "rational", expected: string, critical: boolean}.
The collector receives only prompts and the key digest, not expected answers.
It uses an allowlisted CPU checkpoint and fixed 128-token budget. The
reviewer grades separately with the same precommitted key and model revision.

Run python -m super_professeur.sapiens_independent --help for arguments.
Outputs are exclusive-create files. No network/model download unless
explicitly permitted. Do not expose fresh test data in a public repository.
The pilot thresholds are at least five tasks per domain, 80% correct in every
domain, complete inference, at least three critical tasks and zero critical
errors. These are engineering choices, not a universal standard. The runner
only scores exact text or rational responses; pedagogical and uncertainty
domains therefore cover constrained tasks only. Human rubric review, learning
outcomes, external authorship, contamination audit and authentic inference
logs remain separate requirements. A digest alone cannot authenticate these.
No result is asserted until a real reviewer supplies and runs a fresh suite.
The new protocol does not supersede existing SAPIENS acceptance gates.
