# V4 correction plan — stage 07, offline error audit
V3 final run 49630021750 completed inference and comparison but failed
the quality gate (9/22 checks met). Verified archive digest
9f68d1ec4388f701413ee90b42e61e028b0c9caeac2780f0101f4954f93badd9.
Baseline / arithmetic / final: 72 / 76 / 122 of 348.
Final validation 23/48, transfer 0/48, fresh 4/48, robustness 8/72,
retention 68/72, direct 19/60. Direct outputs: 36 normalized YES of 60;
all robustness successes are base variants, zero reordered-distractor
and counterfactual successes. These are observed patterns, not proven
causes or independent validation.
## Corrective direction
1. Regrade raw observations offline using canonical V3 oracles and
   checkpoint lineage; quantify paired gains and losses rather than
   equating net accuracy changes with individual-case preservation.
2. Develop distinct training-only examples with balanced answer types,
   varied context and quantity ordering; avoid exact and structural
   leakage from V3 evaluation. No copying failed test cases.
3. Compare format-specific failures and semantic failures; direct
   benchmark exact-match can reject equivalent free-text answers.
4. Develop balanced interleaved training and retention-aware selection,
   with a new development set and frozen fresh V4 holdout.
5. Consider a stronger base or verified symbolic tool assistance if
   the tiny 135M pilot still cannot generalize. Neither is implemented
   or authorized by this audit.
No model download, optimization or promotion in the audit. The three
V3 reports become diagnostic evidence, not an untouched V4 test set.
The CLI requires extracted evidence directories and verifies canonical
lineage and suite commitments; it cannot authenticate inference.
