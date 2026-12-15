# V3 contrastive curriculum, stage 01
Verified V2 run 49591029536: 384/384 training, 24/48 validation,
0/48 structural transfer, 16/72 robustness, 48/72 retention; multidisciplinary
gate failed. This motivates a hypothesis of template memorization; not a causal
proof. The previous checkpoint is preserved. The new corpus retains 384
training rows and adds 192 contrastive examples (64 groups), 96 validation
examples (32 groups), 48 transfer examples (16 groups). Three distinct goals
per context, bilingual templates, varied quantity order, independently
computed rational target values, and explicit wrong alternatives. Old V1/V2
evaluation, robustness and retention question strings are excluded. Some
underlying operations overlap by design; public synthetic suites are not
external independent evidence. No actual training or performance claim.
Next: group-level evaluation with baseline comparison, objective/loss design
and bounded runtime experiment after software verification.
