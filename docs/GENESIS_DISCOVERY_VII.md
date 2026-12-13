# GENESIS VII — bounded discriminating experiment design

GENESIS VI Foundation run 49110669993: 723 passed, three skipped, one warning; all four jobs successful, internal retrieval gates and browser smoke passed. No neural qualification or main integration.

VII takes two to five supplied polynomial hypotheses, up to four normalized input variables and sixteen caller-proposed measurement settings. Exact rational predictions reuse the GENESIS VI checked evaluator. Each hypothesis declares an absolute prediction uncertainty, each measurement an absolute instrument error and positive integer abstract cost. Sum the error bounds around the prediction; two closed observation intervals distinguish a pair only if strictly disjoint. This is conditional on the declared bounds and not a probabilistic power calculation.

Enumerate every subset of up to four distinct settings including the empty plan (at most 2517 plans). Among affordable plans maximize the number of separated hypothesis pairs, then minimize total cost, number of settings and lexicographic IDs. The report includes all predictions, intervals, pair gaps, covered and unresolved pairs, structurally indistinguishable pairs on the supplied grid, plan count, reproducible SHA-256 and learner method. No experiment is executed or physical feasibility or safety verified. This finite design is not global experimental optimization, empirical validation or a claim of scientific novelty. No new HTTP endpoint, neural training, paid API or rented compute. CI pending.

CLI: python -m super_professeur.genesis_experiments benchmarks/genesis_experiments_example.json --output experiment-plan.json

Tests cover complementary measurements, budget constraints, touching uncertainty intervals, no affordable experiment, identical models, order invariance, exact gap, maximum plan enumeration, invalid inputs and report integrity. Next: scientific optimization under declared mathematical constraints.
