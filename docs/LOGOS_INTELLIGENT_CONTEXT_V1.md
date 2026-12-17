# LOGOS INTELLIGENT CONTEXT ENGINE V1

Deterministic lexical selection of complete operator-approved files, with Python static import neighbors (one hop, both directions) and mandatory existing edit targets. Exact UTF-8 serialized request byte budget (default 32768), maximum 16 selected files by default. Incremental accounting avoids repeatedly hashing the whole project for each candidate; final serialization is verified. Unauthorized files are not included in the model context. Operator must still redact approved files and task text. This is a heuristic, not semantic retrieval, persistent memory, a tokenizer budget, or a proof of task completeness. Dynamic dependencies and oversized files may be missed; selected files may contain secrets or prompt injection. No model invocation, training, GPU or automatic grants.

CPU validation: 82 passed in 0.12s (65 existing integration/policy/sandbox/bridge tests plus 17 new context tests). Initial ranking tie caused a reverse-dependency ordering test failure; corrected priority so direct lexical relevance outranks dependency bonus. Synthetic 23-approved-file comparison: complete request 20807 bytes, selected 414 bytes (two files), 98.01% reduction in serialized bytes, not tokens or real-world quality.

Reproduce: PYTHONPATH=tools python -m pytest -q tests/test_logos_code_integration.py tests/test_logos_code_execution_policy.py tests/test_logos_code_sandbox_runtime.py tests/test_logos_code_neural_bridge.py tests/test_logos_code_context.py

Tested source blob 5712cdfa3e7c60c70387df2e3c6c9470ee8a7a98; tests blob d9e60137f37bd201699b7da6bb804dbb9415f4f4.
