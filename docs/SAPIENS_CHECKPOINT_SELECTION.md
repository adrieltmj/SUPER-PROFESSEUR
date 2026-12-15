# V3 checkpoint selection — stage 04
Foundation run 49597834815 passed for stage 03. The optional early-stop mode
partitions the 96 canonical V3 validation cases by complete context groups
into 48 development and 48 final-validation cases, leaving the 48 transfer
cases untouched. Each family/language contributes two development and two
final groups. Only development is observed during training. Every 48 optimizer
steps the model is evaluated in inference mode; select by whole-context groups
solved, then exact-answer count, then earliest checkpoint. Stop on first
non-improvement (patience 1), restore the best trained LoRA state and verify its
digest; record observations and actual exposure. At most 144 diagnostic
generations, no extra optimization. Existing training defaults remain unchanged.
This is experimental heuristic model selection, not proof of reduced
overfitting. Same-template final cases remain synthetic and may share structure
with development. Future V3 experimental runner must explicitly use the
final-validation subset, never reuse development as an independent test.
No training performed. No claims of adaptive difficulty or general intelligence.
