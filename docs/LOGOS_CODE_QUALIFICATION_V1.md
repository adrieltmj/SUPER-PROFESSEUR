# LOGOS CODE NEURAL QUALIFICATION V1

Paired task results for code and science, with pass counts, candidate Wilson 95% intervals and paired improvements/regressions. Proposed conservative pilot gate: >=100 tasks in each domain, >=80% candidate code pass rate, more code improvements than regressions, no observed science regression. This is not a frontier equivalence threshold. Independent tasks, a fixed evaluator, matching tool/time budgets and authenticated evidence must be supplied by a trusted evaluator. Hash strings alone cannot establish authenticity. No model execution or promotion occurs here.

Reproduce: PYTHONPATH=tools python -m pytest -q tests/test_logos_code_qualification.py

Local CPU test result: 12 passed in 0.05s on synthetic result fixtures. Tested module Git blob b4508d52f405e8bb21bf8a4063057ea3af368658; tests blob c2233abf1d6a72a7e3345e2f886876c6053d1fe0. GPU training and neural qualification are not performed. V2 recovery remains required. The ten development workstreams have prototype coverage, not completed integration or validated neural competence.
