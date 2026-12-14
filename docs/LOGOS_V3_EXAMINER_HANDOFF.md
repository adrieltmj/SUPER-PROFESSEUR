# LOGOS V3 — External examiner handoff

Status: candidate only. The 21/24 tolerant and 16/24 strict development scores were verified by raw rescoring and two exact inference-only restorations, not an independent examination. The existing eight completion gates are unchanged. No further training is authorized.

## 1. Examiner preparation (outside training infrastructure)

An independent examiner should create 1,200–6,000 distinct questions, at least 100 in every domain/language cell (six domains × French/English). Cover equations, arithmetic means, fraction addition, kinetic energy, rectangle area and Ohm's law. Mix difficulty, wording, integer/fraction/negative values as appropriate, and units. Do not copy training exercises or the public diagnostic/audit suites. Verify that each question's natural-language wording matches its declared parameters, and that any physical assumptions are appropriate. This six-domain examination cannot certify general intelligence or broad educational ability.

The model must receive only the prompt, not its parameters or key. Use exact-value prompts with units where necessary, as the predeclared external grading protocol uses strict exact arithmetic. Do not tune prompts or select checkpoints after seeing scores.

Questions JSON is an array of objects with exactly these fields:

```json
{"id":"<64-character canonical SHA-256>","domain":"linear_equation","language":"en","prompt":"<examiner-authored question>","parameters":["a","b","c"]}
```

Parameter convention for equations: ax+b=c. For means: list of observations. For fractions: two fractions. For kinetic energy: mass in kg, speed in m/s. For rectangle area: two lengths in m. For Ohm's law: resistance in ohms, current in A. Numeric strings may represent exact fractions. Generate the ID as `digest(row_without_id)` from `super_professeur.logos_omega_foundation`. The offline answer key is a JSON object mapping each ID to a canonical exact-value string with the appropriate unit (J, m², V when applicable).

Before any inference, run `validate_questions(rows)` from `super_professeur.logos_omega_examiner`. It checks unique IDs, distinct mathematical problem keys, exclusion of the known corpus and public suites, and coverage. The examiner must independently confirm question provenance and wording; programmatic exclusion does not establish independence from all pretraining data.

## 2. Commit and separate

Compute SHA-256 of the exact bytes of questions.json and key.json independently. Record both hashes with the exam date and examiner identity before sending the questions. Share questions.json and its hash with the operator; keep key.json offline under examiner control. Use the fixed V3 identity from the recovered evidence at docs/evidence/logos-v3-recovery.json: adapter parameter SHA-256 55244418a8a5141679151d0c6785d7dae38ab476b769157976a7a5e6cfe6b7e8; final manifest SHA-256 81b1b1bc3cedf9b34f20429a2b2b76e24132a963586d41786b1a8193780f97c5. Do not generate substitute hashes for missing artifacts. No exam key may enter the GPU or training repository.

## 3. Authorized inference only

The stopped machine must not be restarted until the owner authorizes the exam cost and the question commitment and candidate identity are available. Recover the candidate from `/workspace/super-professeur-omega-lora-api-03/output/adapter-step-144` and verify its manifest, parameter digest and original base identity. Run the evaluator in a fresh output directory:

```sh
python -m super_professeur.logos_omega_gpu_exam \
  --questions questions.json --questions-sha256 "$QUESTIONS_SHA" \
  --adapter "$V3_ADAPTER" --adapter-manifest-sha256 "$MANIFEST_SHA" \
  --adapter-parameter-sha256 "$ADAPTER_SHA" \
  --output "$NEW_OUTPUT" --confirm-evaluation
```

Inference uses the same pinned base, tokenizer, greedy decoding and 384 output token limit for both models. No learning, tools or checkpoint selection. Preserve raw paired outputs, prediction files and report. Confirm their hashes before transferring to the examiner. The 1,200-case minimum entails 2,400 generations; the duration depends on actual output lengths and GPU throughput. Do not promise a fixed cost from the short training pilot. Use an explicitly agreed budget and monitor usage, without interrupting active work contrary to owner instructions. Stop the GPU only after the authorized work and persistent saves are complete.

## 4. Offline grading

The examiner grades both prediction files using the committed key:

```sh
python -m super_professeur.logos_omega_examiner \
  --questions questions.json --questions-sha256 "$QUESTIONS_SHA" \
  --key key.json --key-sha256 "$KEY_SHA" \
  --base base.json --base-sha256 "$BASE_PREDICTIONS_SHA" \
  --candidate candidate.json --candidate-sha256 "$CANDIDATE_PREDICTIONS_SHA" \
  --mode neural_only --output paired-report.json
```

Report counts, accuracy and Wilson 95% intervals in all 12 cells, paired gains/losses, and overall retention. Fixed numeric requirements: at least 90% accuracy and at least 80% Wilson lower bound in every cell, retention at least 95%, and no cell-level aggregate regression. The examiner signs off independently on question provenance, exact bytes, model identity and mode. Software always leaves external_gate_passed and automatic_promotion false; a passing numeric report alone cannot approve a release. Failure must be documented without rewriting thresholds or automatically starting another training recipe.

## 5. Blockers at handoff

- Independent questions and committed offline key not supplied.
- V3 identity and raw evidence recovery completed; two identical 24-case restores and all 27 historical checkpoints verified. Evidence commit e19ef6acce029a05b974328a696662a76ac918d3.
- Evaluator CI 49161113808 passed (655 passed, 9 skipped, 1 warning on Python 3.11; other Python versions and Docker succeeded). Subsequent changes still require CI confirmation.
- Paid inference requires separate authorization after these checks.
