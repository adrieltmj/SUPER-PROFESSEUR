# V7 historical validation: partial offline evidence
2026-12-16. No Actions session, no inference, no training.
The original 224 V7 rows were reconstructed from the committed generator's
scenarios, prompt template and quantity parsing; canonical JSON SHA-256 matched
the corpus commitment recorded by diagnostic run 49770448514:
cfd670c8500cc884eb1f2e9ce6ef105119ed9de0d1c3bf5feb65f0a5e0320026.
The 960 corrective rows were generated locally and validated using the existing
partition guard, then screened against those 224 verified rows. Zero exact or
numeric-template matches on whole prompt/question fields were detected.
159 local tests passed together in an isolated namespace package (not full CI).
Four historical archives V3, V5, R1, R2 were downloaded and inspected read-only;
their JSON reports do not contain the complete historical prompt/question inventory.
Hashes in the evidence JSON are hashes of the retrieved archive bytes, not a new
independent verification of model weights or the historical corpus provenance.
The remaining six inventory categories still require execution of the historical
builders and review of embedded questions, paraphrases, translations and semantic
overlap. Neither global historical coverage nor semantic independence is certified.
Stage 03 remains open; training and evaluation remain locked.
