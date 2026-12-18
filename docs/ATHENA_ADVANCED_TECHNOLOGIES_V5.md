# ATHENA ADVANCED TECHNOLOGIES V5

Additive guided technology practice for ADRIEL / SUPER PROFESSEUR, covering six disciplines and six curriculum levels per discipline. Reuses all 36 previous practice templates and adds 36 distinct French near-transfer prompts. The fixed new prompts are educational examples, not unseen independent examinations.

## Learning flow

1. Select a discipline, initial level (1..6), and deterministic seed.
2. Answer a practice exercise from the existing facade, with a maximum of three valid attempts and one optional hint.
3. Solve a distinct near-transfer prompt. Responses are checked exactly for fractions, finite decimal strings, or listed choices, with the expected unit.
4. Advance one level only if practice was correct (with or without assistance) and the transfer answer was correct on the first attempt without a hint. Otherwise end the session with a recommendation to review the same target.
5. Finish at level 6, without claiming mastery, verified reasoning, or retention.

History records skipped, incorrect, first-attempt unassisted, and supported outcomes separately, including counts of hints and attempts. Stale question IDs and malformed responses are rejected, and status returns detached snapshots. IDs are deterministic context identifiers, not credentials or proof of learner identity.

The advancement rule, retry limit and transfer questions are local pedagogical design decisions. The prompts and option order are reproducible; fixed transfer questions can be memorized. Neither the checks nor their identifiers certify competence or prevent cheating. The tutor does not evaluate free-form reasoning, persist progress, integrate with the app, or train ADRIEL.

Example from repository root:

```python
from tools.athena_technology_tutor import TechnologyTutor
tutor = TechnologyTutor("computing", start_level=1, seed=2)
state = tutor.status()
q = state["question"]
state = tutor.act("attempt", q["id"], "16", "bits")
# Solve the different near-transfer question.
state = tutor.act("attempt", state["question"]["id"], "160", "bits")
assert state["target"] == "computing:2"
```

## Verification

- V5: 9 native unittest methods passed, including 78 parametrized subtests, 18 complete six-level paths (108 target sequences), and 36 additional assisted-practice sequences. Test reference values are explicitly listed independently of the new module's answer table. Tests also check skip, retry and hint outcomes, input bounds, unit handling, stale IDs and detached status.
- V4: all 8 native unittest methods passed again, including its 260 parametrized subtests.
- V1–V3: all 259 parametrized cases passed again via the documented temporary standard-library adapter for pytest's parametrization and raises; pytest remains unavailable locally. The four earlier test-file hashes match their previously published blobs.
- Full repository CI, independent domain review, retention measurement and real neural evaluation remain pending.

Reproduce V5 through the standard library:

```sh
PYTHONPATH=tools:. python -m unittest discover -s tests -p test_athena_technology_v5.py -v
```

Next proposed step: durable, versioned technology learning progress with replay and review recommendations, preserving all existing science progress records.
