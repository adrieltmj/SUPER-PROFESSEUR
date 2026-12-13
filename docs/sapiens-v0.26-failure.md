# V0.26 failure — 2026-12-13
Run 49087257100; commit f91fc006653df94f865853e4e3c7dda7bcd8f708.
Artifact 16665771476; ZIP SHA256 d230692c3b67f9474c4fba66234ddf66479ea75165d630c261767d5456c61999, independently checked against downloaded bytes. Contains report.json and rejected_adapter.safetensors.
128 optimizer steps, 512 contrastive examples, 192 order contrasts, frozen base unchanged.
Validation 29 -> 23/48; transfer 12 -> 23/48; structural diagnostic 0 -> 0/48.
All 24 subtract-then-multiply cases generated N1*N2-N3. Add-then-divide cases generated N1*N2/N3 (12) or N1/N2*N3 (12). All eight product and eight discount cases failed.
Stop repeating LoRA training with these same diagnostics.
V0.27 adds an experimental bounded arithmetic tree search (2–4 ordered quantity labels, four operators, explicit percentage grammar) with model likelihood ranking and tie abstention. It does not train weights, prove semantic correctness, or alter production inference. Unit tests check search coverage on existing development cases; coverage is not ranking accuracy. Separate actual ranking evaluation is still required, as is independent external validation. No automatic promotion and no reduced historical thresholds.
