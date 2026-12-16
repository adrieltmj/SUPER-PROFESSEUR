# V7 corrective stage 02 — SEMANTIC GROUNDING
Preparation only, based on the V7 baseline failure. Isolates selection of
relevant quantity labels from expression generation and arithmetic.
Four synthetic families, two languages, 32 groups, 128 examples (96 train,
32 feedback). A distractor repeats a relevant numerical value; its position
changes in paired prompts. Feedback groups are disjoint, but templates are
shared. Selection is exact-set graded, with separate format and reference
validity checks. No claims of semantic mastery or independent qualification.
Local standalone pytest: 13 passed. Full repository CI, tokenizer checks,
broader distractor types, cross-corpus leakage analysis and trainer integration
remain pending. No model execution, training, workflow added or automatic promotion.
