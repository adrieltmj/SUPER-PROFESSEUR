# LOGOS V3 — private archive preflight
The previous backup report records 118416619 bytes, 59 files and SHA-256
5aafad77dacbfd6b6e77604a90810bf3aed85721b74adaf755e2cfee35e01b93.
The historical archive is not included in this repository and was not
read or independently reverified during this change.
On the tablet, after making the source package available, run:

    python -m super_professeur.logos_archive --archive ~/logos-private-backup/logos-v3.zip --output logos-v3-inventory.json

The command opens the archive read-only, checks the pinned commitment,
rejects unsafe names and oversized archives, hashes each member and
inspects supported safetensors headers without deserializing weights.
The output path must be new. Keep the inventory private.
A passed inventory does not validate tensor values, base model revision,
tokenizer compatibility, adapter target layers, architecture, memory
requirements or inference quality. Unsupported safetensors dtypes fail closed.
The earlier archive report describes adapter/checkpoint backup, not a full
7.61B base model. Before activation identify the exact base model revision,
tokenizer, adapter configuration and shapes, verify compatible local
weights, then perform measured inference and independent qualification.
No activation, download, extraction, RunPod or training is triggered.
