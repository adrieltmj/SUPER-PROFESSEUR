# V7 stage 03 — gradient forensics
The actual R2 logs show all 48 gradients clipped at norm 1. The raw norms range
1.4540–3.9021 (supervised) and 1.4799–3.9158 (contrastive). Median norms are
2.5202 and 2.5381. Mean post/pre norm ratios are approximately 0.405 and 0.401.
AdamW normalizes by running moments: these ratios are not effective learning
rate or parameter displacement ratios. No gradient vector, rejected candidate
snapshot, or optimizer moments were saved, so causality cannot be established.
The next pilot isolates plateau restoration; do not also tune clipping or rates.
New telemetry contract measures actual parameter displacement and relative norm
on immutable before/after tensors, without performing training. A future runner
must explicitly call it, snapshot rejected checkpoints and record optimizer
continuity. Anchor and corrective NLL are separated by source, not interpreted
as individual gradient norms. No training entry point or activation is added.
