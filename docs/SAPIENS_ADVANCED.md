# Phase 11 — advanced structured STEM curriculum

New separate original bilingual corpus: 768 training, 192 validation, 192 transfer tasks, eight domains, sixteen template families. All tasks request two or three intermediate/final values, explicit units and formula traces in canonical answers. Idealized bounded models only. Validation uses different numeric ranges; transfer uses distinct template families, not necessarily semantically independent tasks. No external or private data.

    python -m super_professeur.sapiens_advanced export /workspace/advanced-v1
    python -m super_professeur.sapiens_advanced grade transfer outputs.json

Grade input is a JSON array of {id, steps:[{key,answer,unit}, ...]}. Optional formula strings are accepted but not graded. Exact rational and ordered step/unit comparison, per-domain partial and full-task scores. Formula traces are explanatory targets; this grader does not check free-form proofs or semantic reasoning. Invariants and small regression examples check the deterministic generator, not independent expert certification. No external model run, GPU training, simulation of real experiments, or serving integration. Corpus remains separate from phase 8 GPU runner until a versioned multi-task training format and independent evaluation are established. Exports separate evaluation prompts from answer keys and never overwrite existing directories. No automatic training or promotion.
