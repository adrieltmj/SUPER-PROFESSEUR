# V4 CPU training protocol — prepared, not launched
Source: V3 final adapter artifact 16922420234, run 49626897144.
Preflight: successful run 49686509199, artifact 16949596090.
Exact report SHA-256 is pinned in the authorization wrapper. It checks
the canonical schedule, both evaluation commitments, tokenizer counts
and source lineage before the optimizer is allowed to start.
One CPU job, max 30 minutes; optimization step timeout 25 minutes
to leave room for artifact upload. Hard cancellation can still
interrupt upload. No retry, no automatic promotion, no RunPod.
832 examples including 184 rehearsal rows, 208 maximum optimizer
steps, LR 0.0003, pairwise ranking weight 0.25, baseline and checks
every 52 steps, at most 210 development generations, stop after
two consecutive non-improvements. The final suite is not queried.
The workflow is dormant on the draft branch and requires separate
explicit authorization and an exact branch/message trigger.
Actual CPU duration, training memory and improvement are unmeasured.
The final paired evaluation requires a separate authorization.
