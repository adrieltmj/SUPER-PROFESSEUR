# SUPER PROFESSEUR 4B — operator handoff

## Evidence as of 2026-12-13

- Foundation run 49121648942, commit d8d2db5fa4e0a08e3d30b753b60fc1f9c4b9255b: 972 passed, 4 skipped, 1 warning, four successful jobs; GENESIS 32/32, both retrieval gates, browser smoke, separate real CPU gradient/restart test 1 passed.
- Tokenizer run 49121285989: 384 training candidates encoded, 26,538 supervised tokens, 99–414 tokens per full sequence, 96 reserved prompt lengths checked. No model inference.
- Publisher metadata run 49121648977: 12 exact files, 8,060,915,998 bytes, three LFS weight shards, revision cdbee75f17c01a7cc42f958dc650907174af0554. Manifest archived unchanged in benchmarks/publisher_manifest_49121648977.json. Its SHA-256 is a7e64ee82a1b166d22d280ee7f458fed0fee9f7d3802372de2e67b08fdd50874. Cross-check sizes of all six previously downloaded tokenizer files and tokenizer.json LFS SHA-256. The weight shard hashes are publisher declarations, not measurements of downloaded weights.
- Main unchanged. No new expenditure or weights acquired. This handoff does not authorize training.

## Before execution

The operator must approve use of the 384 original synthetic train records (not the 96 reserved rows, historical or editorial texts), review rights and provenance, and separately obtain an independently authored/custodied evaluation sheet with 60–150 cases and key commitment. No answer key may enter training. Review complete target environment, including transitive dependencies and wheel provenance. No assertion of independent validation based on a self-authored sheet. The local operator must explicitly authorize any machine costs and bandwidth. The present software supports a bounded rehearsal, not a full campaign.

## Commands for a previously authorized Linux x86-64 CUDA 12.8/BF16 host

Choose a host with provisionally 24 GiB VRAM, 32 GiB available RAM and 30 GiB free disk; measured memory requirements remain unknown. Run each stage only after the previous succeeds. Review the pinned checkout and package sources.

```bash
git clone --branch sapiens/knowledge-pilot-v1 https://github.com/adrieltmj/SUPER-PROFESSEUR.git
cd SUPER-PROFESSEUR
git checkout d8d2db5fa4e0a08e3d30b753b60fc1f9c4b9255b
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install torch==2.8.0 --index-url https://download.pytorch.org/whl/cu128
python -m pip install . -r requirements-neural-pilot.txt
python -m pip check
python -m super_professeur.sapiens_model_acquisition manifest --output publisher-manifest.json
```

Review manifest; it must match a7e64ee82a1b166d22d280ee7f458fed0fee9f7d3802372de2e67b08fdd50874. Installation commands are provisional, not a complete lock or a tested GPU environment. ONLY after explicit local download permission:

```bash
python -m super_professeur.sapiens_model_acquisition fetch publisher-manifest.json ./qwen4b --expected-manifest-sha256 a7e64ee82a1b166d22d280ee7f458fed0fee9f7d3802372de2e67b08fdd50874 --confirm-local-weight-download --output acquisition.json
```

Retain acquisition.json and its model_inventory_sha256 after verification. Once the independent custodian provides sheet.json (not key), inspect:

```bash
python -m super_professeur.sapiens_pilot_readiness inspect ./qwen4b sheet.json --inventory-sha256 TRUSTED_INVENTORY_SHA256 --output inspect.json
```

The operator must create a factual declaration using the exact bindings in inspect.json and the scope defined in docs/SAPIENS_NEURAL_PREPARATION_VII.md. Do not fabricate review records or treat hashes as authenticating permissions. Retain canonical declaration SHA-256 separately. After all actual review and authorization:

```bash
python -m super_professeur.sapiens_pilot_readiness rehearse ./qwen4b sheet.json --inventory-sha256 TRUSTED_INVENTORY_SHA256 --declaration declaration.json --declaration-sha256 TRUSTED_DECLARATION_SHA256 --confirm-local-rehearsal --output rehearsal-4b
```

Replace uppercase placeholders with verified real digests. This runs a two-update trajectory, repeats second update to check restoration (three optimizer calls), measures GPU peaks and saves checkpoints. Do not run as a background task here or automatically rent compute. Stop on any error, retain report/logs, and diagnose before repetition. Full training needs separate implementation/authorization and evaluation. No general neural competence established. New evidence-consistency tests pending CI.
