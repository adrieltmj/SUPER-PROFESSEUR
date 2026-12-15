# Phase 3 — sparse retrieval and local PDF extraction

Private vector search: GET /v3/research/documents/vector-search?q=energie. TF-IDF/cosine vectors are generated on demand from the user's bounded corpus, with a small explicit French/English scientific term map. No trained embeddings, persistent vector database, or unrestricted semantic understanding. GET /v3/research/documents/compare?left=DOI&right=DOI returns lexical similarity and common term candidates with document checksums. Similarity is not scientific agreement. Existing lexical search is unchanged. No external API, GPU, or added Python dependency.

Local PDF operator CLI (Linux only, distribution-maintained Poppler /usr/bin/pdftotext):

    python -m super_professeur.prometheus_pdf local.pdf --rights-confirmed

Only trusted local PDFs for which the operator has rights. Output is JSON on stdout, including extracted text and source/text hashes. Import text into the existing private document API separately, respecting its request limit. No public PDF upload route, no network download, no automatic ingestion. Maximum 5 MiB input, pages 1–20, 20,000 extracted characters, child CPU/address-space/file size limits and wall timeout. This is not an OS sandbox, does not independently verify licenses, does not verify completeness or layout, and does not support OCR, encrypted documents or embedded objects. Keep parser patched and do not use for hostile documents until sandbox/security review. Unit tests simulate parser output; real Poppler integration and multi-platform qualification are pending. Scientific graph, validated contradictions, true semantic embeddings and persistent vector indexing remain future work.
