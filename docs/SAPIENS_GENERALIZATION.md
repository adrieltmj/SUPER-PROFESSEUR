# Corrective generalization protocol
The optional V2 training flag --generalization-check adds 72 synthetic
evaluation prompts in 24 matched groups: original wording, reordered
quantities with a distractor, and a counterfactual quantity change.
Three composition families, two languages, four groups per combination.
The questions are disjoint from the V2 corpus by exact text and numeric
ranges. Formula targets are independently checked by exact arithmetic.
Before/after reports are regraded from raw output; all three questions
must pass for a robust group. Require 75% in each variant and language,
75% robust groups, improvement in robust groups, no regression and
complete inference. Adds 144 inference calls if explicitly enabled.
This is a public synthetic diagnostic, not a private benchmark or proof
of general reasoning. It tests robustness on familiar operation families,
not all unseen structures. The V2 structural transfer gate remains in
force. No training, GPU, deployment or qualification triggered here.
