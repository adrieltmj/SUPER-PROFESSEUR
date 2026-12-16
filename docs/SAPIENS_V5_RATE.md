# V5 stage 04 — conservative learning-rate controller
V4 used a fixed 0.0003 learning rate and retained the original
checkpoint. V5 proposes an initial ceiling of 0.0001, warmup from
0.00005 over eight steps, halving after a checkpoint without
improvement (floor 0.0000125), and stopping after two consecutive
non-improvements or 184 steps. Checkpoints align with the four
46-batch blocks from stage 03. The future runner supplies verified
selection decisions, not final heldout results. A regression requires
restoring the selected safe checkpoint and resetting AdamW state before
continuing; consumed examples are not replayed. The runner must bind
expected hashes to the actual selector, enforce finite losses and
gradients before each update, and restore the best state at halt or
on exception. Controller acknowledgements alone do not prove tensor
restoration. No optimizer or model call in this module. The smaller
rate is an experimental choice, not an established optimum; it may
slow learning. Tests cover control flow and bounds, not neural efficacy.
