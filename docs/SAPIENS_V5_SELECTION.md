# V5 stage 07 — checkpoint selection and rate coordination
The selector regrades complete, committed development observations
at steps 0, 46, 92, 138 and 184. It refuses losing any initially
correct case or any case gained by the selected best checkpoint.
Eligible candidates are ranked lexicographically: fewer critical
failures, stronger weakest domain-language score, more complete
groups, higher macro accuracy, more correct answers; ties retain
the earlier state. It derives learning-rate decisions itself and
blocks subsequent optimizer steps pending rollback acknowledgement.
The expected rollback hash comes from the selected checkpoint,
not from an arbitrary caller-supplied value. The final state must
also be acknowledged before selection completes. This is an
experimental conservative policy: it may reject candidates with
higher overall accuracy. Final prompt exclusions are supplied by
the future runner; final answers are not used by the selector.
The canonical V5 evaluation suite, actual tensor snapshots,
optimizer-state reset, and independently verified observations
remain integration requirements. No model or optimizer calls,
no training, no automatic promotion.
