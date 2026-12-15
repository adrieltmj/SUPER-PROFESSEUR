# PROMETHEUS V3 — phase 1
Extends V2 with OpenAlex and Zenodo DOI metadata adapters. Existing limits (20 items, 256 KiB response, no redirects, explicit network authorization) remain. OpenAlex guest access may be limited or rejected; no API key is transmitted or paid usage enabled. Zenodo returns metadata envelopes; only DOI, title, year, type are stored. No remote full text retrieval. Provider docs: https://help.openalex.org/api/ and https://developers.zenodo.org/.

    python -m super_professeur.prometheus "quantum mechanics" --provider openalex --allow-network
    python -m super_professeur.prometheus "research data" --provider zenodo --allow-network

Private text intake: authenticated POST /v3/research/documents with doi, title, text, license, attribution, rights_confirmed=true. Only user-supplied authorized plain text, up to 20,000 characters (also subject to global request size), 100 documents per user. Rights declarations are not independent license verification. No copyrighted text without permission. Store text privately per account, not in the teaching corpus. GET /v3/research/documents/search?q=energy yields exact offsets, excerpts, attribution, source and content checksum. DELETE /v3/research/documents?doi=... removes user's record. Lexical retrieval, not semantic embeddings; passages are split by bounded character offsets. No model inference or code execution from content. Local prototype, not encrypted at rest.

Tests cover simulated providers, rights, ownership, deletion and integrity; no live API calls. arXiv/PubMed native identifiers, PDF extraction, vector search, citation graphs and scientific claim review are later phases. No automatic teaching promotion or training.
