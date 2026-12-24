# ATHENA ADVANCED TECHNOLOGIES V9 — Reference audit and multi-step reasoning

An additive extension of V8 (parent 188f3286dcc3dbf594d92c0ce1a69a00fb6bdc72).
No V8 prompt, answer, ID, split or manifest payload is modified.

## Local review of the V8 reference bank

The arithmetic/logic audit reports all 108 existing records. It recomputes
59 bounded claims across 38 records (including exact rational arithmetic,
graph reachability, boundary values and definite Boolean cases), compares
them to separately declared values and selected required phrases, and binds
the report to the original record IDs. The remaining 70 have no numerical
oracle. All 108 still need a full expert review for factual accuracy, context,
provenance and pedagogical quality. Local passage is not independent scientific
verification; the code does not interpret every sentence or certify assumptions.

## V9 training-only augmentation

18 new multi-step scenario families, covering stages 4–6 of all six existing
technology disciplines. Each family has two numeric variants and more than
one requested result. Independent-of-rendering formula functions compute
exact numbers and compare them with manually declared reference tuples before
export; failures abort generation. These are local synthetic cases, not externally
validated research or operational deployment instructions.

| Split | V8 records preserved | New | Total |
|---|---:|---:|---:|
| Train | 72 | 36 | 108 |
| Development validation | 36 | 0 | 36 |

Variants are kept in the same training family. Normalized prompt fingerprints
can match inside that family, but exact prompts cannot repeat. Cross-family
and previously known corpus collisions are rejected; the held-out metadata
check is extended to reject V9 families/fingerprints. The V8 development
validation JSONL bytes and SHA-256 remain unchanged. There is still no final
independent examination here and no claim of semantic disjointness.

## Reproduce on CPU

```sh
python -m tools.athena_technology_reasoning --audit-only
python -m tools.athena_technology_reasoning --split train --output /tmp/athena-v9-train
python -m tools.athena_technology_reasoning --split validation --output /tmp/athena-v9-val
python -m pytest -q tests/test_athena_technology_v8.py tests/test_athena_technology_v9.py
```

Only one split is exported per directory; existing directories are rejected.
These data do not match the old V3 trainer's approved checksum. Training must
not be launched with this candidate without an independently reviewed, frozen
dataset and a separately authorized training configuration.

Next proposed gate: ATHENA V10 — freeze the candidate and review protocol,
define independent sealed qualification criteria across levels/domains, then
wait for authentic evaluation evidence. No GPU rental, model training,
published test answers, app build or production certification in V9.
