# V4 stage 02: response format balance
Development branch only while preceding CI finishes.
144 synthetic training-only examples, 48 matched contexts; 72 per
language (French/English). Four domains (math, logic, science,
uncertainty), 18 examples per domain/language. Every context has two
complementary binary questions and one value question. 48 YES, 48 NO,
42 numbers, 6 UNKNOWN. Exact normalized prompt exclusion against
historical V1/V2/V3 indexed corpora and V3 direct train/eval.
This does not guarantee semantic independence. The old V3 binary
training examples were already balanced; the new corpus tests a
different hypothesis: context-conditioned format and polarity rather
than label counts alone. No optimizer called. Future evaluation must
use newly designed holdouts, not these training groups. No claim of
bias reduction until real comparison. No change to main or RunPod.
