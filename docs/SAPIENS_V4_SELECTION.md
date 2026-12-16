# V4 stage 08 — development checkpoint selection (draft)
The selector compares a baseline (step 0) and candidate checkpoints at
52, 104, 156 and 208 optimizer steps. No candidate may lose a case
correct at baseline on the committed development set. Eligible states
are ranked by fewer critical failures, worst stratum/language accuracy,
macro accuracy, complete groups, total correct, and earliest step.
Two consecutive non-improvements stop selection. If no eligible
improvement occurs, keep step 0. The restored adapter digest must match.
Raw observations are regraded using exact, rational or grounded indexed
targets. The caller must supply an independently prepared canonical
development suite and normalized exclusions covering training and final
holdouts; this API does not authenticate their provenance. Seven strata
and both languages are required. Stage 09 must construct and freeze
those suites. This component selects metadata only, not tensors: a
future runner must save actual snapshots, consume the rehearsal plan,
collect observations and restore the selected checkpoint. Strict
baseline preservation may block all candidates. Development results
are not qualification. No optimizer or RunPod invoked. Draft branch.
