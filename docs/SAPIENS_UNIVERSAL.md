# Phase 10 — original bilingual multidisciplinary pilot

Generate a separate dataset, without changing the pinned arithmetic curriculum or existing GPU runner:
    python -m super_professeur.sapiens_universal export /workspace/universal-v1
    python -m super_professeur.sapiens_universal evaluate transfer outputs.json

Ten domains, two template families each, French and English. 800 supervised examples, 200 validation questions, 200 transfer questions from excluded families. Separate answer keys and prompts. Exact rational targets and invariant checks; template-defined methods. Coverage is quantitative introductory tasks, not comprehensive disciplinary expertise, empirical validation, creativity or pedagogical effectiveness. The pedagogy domain concerns numerical learning indicators only. The logic domain uses bounded Boolean counting. Engineering uses idealized examples, not real-world design certification. Domain/family separation does not establish semantic independence; e.g. several scientific families share mathematical operations. No external or private data. Unit checks are exact strings; no semantic grading of explanations. Evaluation reads supplied outputs, does not authenticate model execution. No actual training, no integration with existing GPU runner, no automatic promotion. Independent expert review and broader real-world held-out evaluation remain necessary.
