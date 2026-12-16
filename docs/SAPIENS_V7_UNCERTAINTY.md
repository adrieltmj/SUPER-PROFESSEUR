# V7 corrective stage 05 — UNCERTAINTY CONTROL
Offline preparation only. 256 synthetic bilingual exercises, 192 train and 64
feedback cases in 32 groups; train/feedback groups do not overlap. Each group
pairs complete facts, missing data, contradictions, and irrelevant distractors
in both languages. Status and exact result or affected field are graded separately.
The 64 feedback examples include 32 solvable, 16 missing and 16 conflicting cases,
preventing blanket abstention from obtaining a perfect score.
Local standalone pytest: 17 passed. Corpus SHA-256:
484f29adbf9aafd6ed99fa6c84f5c4bfdbe9c14ef2e6ea47e0b55e96f3fcb233
All cases use four synthetic multiplicative templates and explicit named fields;
this is not free-form uncertainty calibration or independent neural qualification.
Full repository CI, cross-corpus checks, tokenizer checks, integration and neural
validation remain pending. No workflow, model execution, training, or promotion.
