# SAPIENS V6 — stage 02: objective balance
V5 weighted positive cross entropy per active token and added the mean
ranking penalty over rejected examples only. This can make objective
composition depend on response length and pair availability. It does not
prove that either caused V5 regressions.

V6 implements a differentiable example-normalized cross entropy with
50% rehearsal and 50% corrective contribution in the four-example batch.
A pair penalty is normalized over the entire batch, not over the paired
subset. Predeclared arms: supervised only, and ranking coefficient 0.1.
Both require a separately authorized, controlled experiment using the same
starting tensors, data order, optimizer settings, and evaluation protocol.
Canonical source validation, negative verification, schedule and frozen
state checks remain trainer responsibilities. The module alone does not
run a model, optimizer, or training, and does not claim a quality gain.
