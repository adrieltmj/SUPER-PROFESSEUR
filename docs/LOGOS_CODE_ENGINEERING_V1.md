# LOGOS SOFTWARE ENGINEERING V1

Bounded in-memory editing of text projects. A failed edit cannot modify the original dictionary; SHA-256 preconditions prevent stale edits. New Python text is parsed without execution. No filesystem application, model integration, deployment, build verification or runtime sandbox is supplied. Hidden paths are deliberately excluded. This is not a general filesystem security boundary, nor a release qualification.

Reproduce: PYTHONPATH=tools python -m pytest -q tests/test_logos_code_engineering.py

Local CPU evidence: first run 16 passed, 1 failed (root path '.'); corrected and rerun 17 passed. Tested module Git blob c1bf3ce1b5f506b16c1ea0356698785d164d4505; test Git blob 828f06aff20ea1737f8d83fe508e26f81dedbc15. No GPU training.
