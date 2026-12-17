# LOGOS METACOGNITIVE ENGINE V1

Authenticated, model/suite-scoped evaluation batches. Six skills, pass rates, mean confidence, Brier score and Wilson lower 95% interval. Proposed advisory thresholds: fewer than 30 observations requests more evidence; lower bound below 80%, overconfidence gap above 10 percentage points or Brier above 0.15 requests external verification. These are engineering policy choices, not established universal standards. Confidence must be captured before scoring. The evaluator is responsible for task independence, completeness, provenance, scoring and secret-key protection. Wilson intervals assume suitable independent observations; these statistics do not establish general competence or subjective consciousness. No real neural inference, automatic routing, training, deployment or qualification occurs.

Local CPU run: 124 passed in 0.22s, 112 previous and 12 new tests on synthetic batches. Reproduce: PYTHONPATH=tools python -m pytest -q tests/test_logos_code_metacognition.py
Source blob 7dda72b81436c6e7bad887b6aaa45820dfc6f316; tests blob 175c37904a285314eacccf5d884c13b091cab254.
