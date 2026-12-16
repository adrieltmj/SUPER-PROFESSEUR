# SAPIENS V6-R1 — reinforced diagnostic protocol
Integrate eight bilingual bridge examples (four per language) as replacements
for existing corrective method examples, not extra training exposures.
Keep all 48 rehearsal examples and 40 original corrective examples per arm.
Preserve 24 updates per arm, seed, rates, model, evaluation suites, time
budget and objective arms. Select bridge examples only from legacy training,
with no exact question overlap with the planned original exposures or V5
evaluation; numerically wrong negative targets are checked independently.
This is a controlled formatting intervention, not demonstrated improvement.
Legacy experiment digest is pinned to the actual successful diagnostic.
Runner supports explicit --protocol reinforced --mode plan and separately
authorized --mode preflight --confirm PREFLIGHT-V6-R1. Reinforced training
is deliberately rejected even with TRAIN-V6 until a new actual preflight
and a separate implementation/authorization review. No workflow activated.
Tests use synthetic tokenizer; actual model token lengths, latency and
neural gains are not verified. No final holdout evaluation or promotion.
