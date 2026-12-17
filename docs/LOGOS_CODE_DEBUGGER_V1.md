# LOGOS AUTONOMOUS DEBUGGER V1
Static Python traceback triage with bounded inputs, ambiguous suffix rejection, AST syntax checks and a suggested repair workflow. Never executes target code or writes target files. A local frame is a hypothesis, not proof of root cause. Exception message payload is omitted, but function names and custom exception names may still contain sensitive text; do not expose raw reports to untrusted services. Does not handle all traceback formats, exception groups, dynamic behavior or autonomous patch validation. Not connected to the neural model yet.

Run: python -m pytest -q tests/test_logos_code_debugger.py
Local reference run: 15 passed; module Git blob 7f6b9d5eaa08ff8ebf73fdb9d992d6f4bd3bde10. No GPU or neural qualification.
