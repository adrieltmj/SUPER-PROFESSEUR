# V7 corrective historical screening — prevalidation stage 03
Adds an offline screen for exact normalized prompt/question matches and numeric
template matches, retaining source names and SHA-256 commitments. Unicode NFKC,
casefolding, apostrophe normalization and whitespace collapse are explicit.
The inventory adapter covers seven source categories using existing historical
builders, including V1–V6 exclusions, original V7, R1 positives, historical
method probes, direct training and replay anchors. Categories may overlap.
12 standalone pytest tests passed on synthetic cases (no model).
The complete historical inventory and 960 corrective rows have NOT been screened
together in this session; inventory adapter integration remains untested.
Numeric template matching is a limited heuristic on entire fields, not a
semantic similarity check; embedded questions, paraphrases, translation and
other historical sources require additional review. Exact collision reports
must be resolved before activation. No trainer integration or authorization,
no workflow, inference or training. Stage 03 remains open.
