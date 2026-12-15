# Phase 9 — local experimental registry and preflight

Run on an existing operator-controlled GPU machine, not as a provisioning command:
    python -m super_professeur.sapiens_preflight --volume /workspace --profile smol135 --mode lora

Checks installed package metadata, visible CUDA device, free VRAM and volume space. Does not prove compatibility, storage persistence or sufficient peak memory. Weight estimate is theoretical, not peak VRAM. No live GPU test or cost estimate.

After a trusted completed phase 8 run:
    python -m super_professeur.sapiens_registry --registry /workspace/registry register /workspace/sp-pilot
    python -m super_professeur.sapiens_registry --registry /workspace/registry list
    python -m super_professeur.sapiens_registry --registry /workspace/registry select MODEL_ID
    python -m super_professeur.sapiens_registry --registry /workspace/registry rollback

Registration recomputes internal arithmetic retention from recorded outputs, verifies checkpoint files and run metadata, copies adapter files into content-addressed local storage (50 models maximum). Selection rejects internally failing models; rollback switches the experimental selection to the previous selection event. Neither action changes the application model. No serving integration, automatic promotion or external scientific certification. Reports are self-reported, not signed or independently authenticated; replay diagnostics are not present in phase 8 report, so replay provenance cannot be independently reconstructed. Only trusted local artifacts; SQLite and files are not an immutable or encrypted archive. A crash between file copy and DB commit can leave an orphan directory, which is rejected on subsequent registration and requires operator inspection. No GPU provisioned.

Unit tests cover mocked registration, failed gate, rollback and checksums. End-to-end real-run registration, dependency compatibility, CUDA training, expanded multidomain corpus and independent evaluation remain open.
