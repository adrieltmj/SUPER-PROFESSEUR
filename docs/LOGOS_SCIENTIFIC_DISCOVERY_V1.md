# LOGOS SCIENTIFIC DISCOVERY ENGINE V1

Bounded symbolic monomial search y = c * product(x_i ** p_i), one to four inputs, integer exponents -2..2, dimensionless rational coefficient, seven SI base dimensions. Caller supplies coherent SI coordinates with strictly positive inputs, exact training data and bounded rational holdout tolerances. Enumerates at most 625 exponent combinations. Fits frozen before evaluation; reports all fitting candidates, holdout scores and first contradictory observation without selecting a winner. Dimension and coordinate disjointness do not prove scientific validity or independence. No unit conversion, uncertainty on input variables, noisy training fit, arbitrary symbolic expression discovery, measurement provenance authentication, causal inference, novelty search, model inference or automatic teaching. No training or GPU provisioning.

CPU local validation: 153 passed in 0.28s for the integration/policy/sandbox/bridge/context/memory/learning/metacognition/reasoning/discovery regression suite; 14 new discovery tests. This is software testing, not neural qualification. Reproduce new tests: PYTHONPATH=tools python -m pytest -q tests/test_logos_scientific_discovery.py

Tested source blob 3792e59c0943fbd92109a4dd560d3d7e723488fa; tests blob 0a4c3d78a1e28b85097348a444a8df3d0ebb4207.
