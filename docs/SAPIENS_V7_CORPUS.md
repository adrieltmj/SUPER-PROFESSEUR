# V7 stage 05 — bilingual training-only corpus
224 candidate examples, 192 grounded methods across six families, plus 32
paired uncertainty/answerable examples. Each group has two English and two
French variants. Method variants move and change an irrelevant serial number,
changing the required quantity indices while preserving the numeric answer.
Targets are checked against independently calculated exact Fractions.
Uncertainty pairs contrast missing duration with explicit duration.
Exact historical prompt/question exclusions span available V1–V6 sources
and evaluation sets; they do not establish semantic independence.
No development answers or final holdout examples are imported into training.
This is a separate candidate for later curriculum experiments: the V7
matched restoration-policy pilot remains frozen at the R1 corpus and schedule.
Tokenization, semantic review, progressive scheduling, actual training and
independent qualification are not completed. No training activation.
