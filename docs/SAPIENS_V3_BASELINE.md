# V2 baseline only — V3 experimental stage 03
Foundation tests run 49615141718 succeeded on Python 3.11/3.12/3.13
and Docker. The previous saved V2 artifact 16903087567 was confirmed
available. To avoid launching the full 150-minute V3 workflow, use the
separate manual SAPIENS V2 baseline for V3 workflow with EVAL-V2.
One CPU job, 30 minute ceiling, 348 diagnostic cases, no optimizer.
Actual torch tests and tokenization preflight precede evaluation.
Outputs include raw and regraded observations and suite/adapter
commitments. RunPod is not involved. The full five-job workflow remains
manual and unchanged; it would repeat baseline evaluation if launched
as currently written. Reuse the baseline report in a later staged
execution rather than pay for a duplicate evaluation. No dispatch or
neural training was performed in this change.
