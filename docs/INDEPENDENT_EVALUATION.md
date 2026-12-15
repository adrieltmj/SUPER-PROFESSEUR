# CH09 — Independent evaluation protocol

The numeric pilot is not a certification of general reasoning, scientific knowledge or teaching ability.

1. An independent evaluator prepares 60–240 original numeric questions, with at least 20 per language (French/English) and 15 per domain (arithmetic/algebra/measurement). Each question specifies its requested numeric unit, where applicable. The evaluator keeps answers outside the model environment.
2. Freeze the cases and reference answers using freeze(cases, references). Retain the manifest and private references independently. Verify semantic overlap, provenance and answer validity manually; the code only detects exact normalized overlap against the synthetic curriculum.
3. Run infer(model, cases, manifest) on the baseline and candidate separately. Supply no reference answers to inference. Record the checkpoint and adapter hashes, inference configuration and operator identity separately; reports alone do not authenticate model provenance.
4. Compare using compare(cases, references, manifest, baseline, candidate). The pilot requires full completion, valid candidate numeric outputs, at least 85% overall and 80% per language/domain, improvement over baseline and no case regression. These are provisional engineering thresholds, not statistical proof.
5. Keep raw outputs and the frozen manifest for review. Do not tune against this evaluation; after disclosure use a newly curated benchmark for subsequent qualification.
6. Independent human review must additionally assess scientific correctness, pedagogy, uncertainty, safety and reproducibility. The numeric pilot never grants release permission. No automatic training, network downloads or deployment are performed.

Unit-test fixtures are artificial and must not be reported as model performance.
