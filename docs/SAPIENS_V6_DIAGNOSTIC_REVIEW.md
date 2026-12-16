# V6 diagnostic review — corrective preparation
Pinned successful diagnostic run 49745606249; artifact 16974656952.
The baseline has 10/56 correct development answers and 0/28 complete
groups. V5 lost four baseline answers after 46 updates and two after
92, with French regressions. The 20 method probes have no strict
success. Distinguish bare executable expressions, wrong arithmetic
results, invalid references, missing format and strict correctness.
Do not repair outputs in the qualification score. No reserved final
evaluation performed. The review replays pinned raw observations offline.
Candidate format bridge: at most 64 bilingual legacy training examples,
converted to EXPR/ANSWER with independent arithmetic checks, family
balancing, exact prompt and V5 evaluation question exclusions. These
are reformatted examples, not independent new knowledge. Never copy
development errors or their questions into training. Wrong contrasts
come only from verified wrong legacy training answers. No active
experiment changes: existing preflight remains tied to the original
plan. To adopt the bridge, revise both matched arms identically,
preserve original replay, pin a new experiment and obtain a separate
tokenizer/runtime preflight and authorization. No new inference or
optimizer execution in this change. No proof of capacity limitation.
