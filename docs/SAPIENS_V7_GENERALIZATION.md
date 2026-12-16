# V7 corrective stage 07 — GENERALIZATION
Offline preparation: 128 bilingual synthetic examples in 64 paired groups,
16 contexts, four arithmetic families. 64 training cases and 64 transfer cases
use disjoint context IDs, group IDs, prompt strings and row IDs. Transfer also
changes numeric ranges and puts the question and distraction before the facts.
This checks a limited context shift: families and sentence templates remain shared.
No claim of semantic independence, cross-corpus leakage elimination, or model mastery.
Transfer cases must not be used for training or repeated candidate selection.
18 standalone local pytest cases passed (module imported without package wrapper).
Full repository CI, independent review, tokenizer checks and trainer integration
remain pending. No model calls, training, workflow or automatic promotion.
