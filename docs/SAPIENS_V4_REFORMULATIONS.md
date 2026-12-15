# V4 stage 06: reformulation robustness (draft)
96 synthetic training examples in 32 groups, with 48 per language.
Each group contains one base problem, one reordered paraphrase with an
irrelevant quantity, and one counterfactual that changes just the first
relevant value. The paraphrase must preserve the exact rational result;
the counterfactual must change it. Quantity reference expressions are
recomputed from textual order. Four families: printing, temperature
change, cable cutting, and energy consumption.
Known-value tests and canonical validation are included. No exact
normalized prompt overlap is allowed with previous corpora and V3
suites. This is not independent semantic validation, and using these
training groups for qualification is prohibited. A fresh V4 holdout
must be prepared before training. No optimization or release.
Draft branch pending validation of preceding modules.
