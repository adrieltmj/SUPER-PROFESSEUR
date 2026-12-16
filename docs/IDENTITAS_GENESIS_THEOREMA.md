# IDENTITAS 06 — GENESIS THEOREMA
Offline prototype for polynomial identities with rational coefficients, up to
three variables and total degree eight. Exact coefficient comparison gives
a proof for polynomial identities over rationals and reals. A nonzero
residual is refuted using a Cartesian grid of d+1 distinct values per variable,
which suffices by the univariate root bound and induction on variables.
At most 729 grid points are needed. Binomial identities are reconstructed by
repeated multiplication and checked against combinatorial coefficients.
The verify_identity and discover_binomial entry points enforce input bounds;
other helpers are internal and require validated inputs. No general theorem
proving, formal proof assistant integration, novelty search, independently
authenticated review, or neural execution. 26 standalone pytest tests passed
in 0.06 s, isolated namespace package. No GitHub Actions or RunPod activation,
training or automatic promotion. Full repository integration remains pending.
