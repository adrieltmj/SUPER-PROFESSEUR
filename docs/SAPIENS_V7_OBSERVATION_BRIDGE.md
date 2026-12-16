# SAPIENS V7 observation bridge

Opt-in offline entry point: super_professeur.sapiens_v7_observation_bridge.postprocess. Accepts the observed() envelope with completed ordered raw outputs. Expected IDs and suite/adapter identities must be supplied by a trusted caller. The reviewed question, schema, evidence and mapping must originate externally; no gold answer field is accepted. Matching identity fields does not independently authenticate the report or review. This is an adapter for completed observations, not a modification of the live runner or an automatic inference trigger.

Local reconstructed native environment: 149 tests passed, including 16 new bridge tests; 17 subtests passed. Historical artifact 16985890126 ZIP SHA-256 df82f33d62683ea5f11bd0675710db9971c7abd4faec7501a9ec77ac75a2012f verified. All 56 outputs preserved, 0 reviewed, 0 assisted candidates, historical neural score 0/56 unchanged. Expected IDs for this replay came from the same archive, not an independently rebuilt suite. No model calls, training, independent qualification or full-repository CI. Main unchanged. 

Reproduce committed bridge tests with python -m pytest -q tests/test_v7_observation_bridge.py.

## Bound observation entry point

Use postprocess_bound with the complete ordered suite and separately trusted SHA-256 commitments for the suite and observation report. This checks that reviewed questions match the committed questions and that the raw outputs have not changed. Assistance is limited to method rows; reference answers are not passed to the assistant. Commitments do not by themselves establish provenance. The original lower-level entry point is not a substitute for this bound entry point. Local reconstructed environment: 161 tests and 17 subtests passed, including 12 new tests. No live inference, training, independent qualification, or full-repository CI.
