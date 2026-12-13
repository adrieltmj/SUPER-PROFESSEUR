# GENESIS SUPREME IV — bounded nonlinear dynamical simulation

SUPREME III Foundation run 49112945550: 821 passed, three skipped, one warning; four jobs successful, internal retrieval gates and browser smoke passed. Main unchanged.

This stage adds simulation of user-specified autonomous polynomial vector fields with up to four normalized states, degree <=3, horizon <=20, base steps 4–128. Compare RK4 at h, h/2, h/4 and explicit Heun at h/4 on the common output grid. The maximum coordinate-wise absolute differences are diagnostics against a declared tolerance, not rigorous error bounds. The field is not inferred. Reject invalid inputs, stop when finite or magnitude limits are exceeded, and report disagreement rather than physical validation. For up to two proposed polynomial invariants, compute the Lie derivative exactly with rational coefficients and measure drift along the sampled fine trajectory; a nonzero Lie derivative does not establish conservation. No claim of existence/stability over the full interval, precision between checkpoints, physical feasibility, empirical validity, external independence or novelty. Float replay is same-environment only. Local CLI, no GPU, API, training or production promotion.

CLI: python -m super_professeur.genesis_nonlinear benchmarks/genesis_nonlinear_example.json --output dynamics-report.json

Tests compare harmonic oscillator and nonlinear logistic trajectories to analytic references, cover constant four-state systems, disagreement, false invariants, magnitude stops and malformed input. CI pending. Next: multicriteria scientific decision support with explicit tradeoffs. Neural readiness is still gated by the audit defined in SUPREME II.
