# PROMETHEUS V3 — phase 2
Native arXiv Atom and PubMed ESearch/ESummary adapters support papers without DOI. Separate bounded SQLite store (10,000 native identifiers), authenticated local title search, checksums, no cross-provider DOI reconciliation yet. Each acquisition explicitly authorized, 20 records maximum and 256 KiB per response; no remote document downloads or background polling. arXiv XML DTD/entity rejection, fixed endpoints and no redirects. Follow provider rate limits and policies, no batch automation.

    python -m super_professeur.prometheus_native "quantum mechanics" --provider arxiv --allow-network
    python -m super_professeur.prometheus_native "genomics" --provider pubmed --allow-network

GET /v3/literature/native/search?q=quantum&provider=arxiv
GET /v3/research/documents/analyze?doi=10.1234/abc

Private document analysis returns ranked word candidates and explicitly delimited math or simple equation lines, with exact source offsets and original document checksum. No equation evaluation, no semantic claims, no training. This is lexical candidate extraction, not full conceptual understanding. PDF extraction is deferred until a bounded isolated parser and dependency audit are available. No live provider validation in tests. See https://info.arxiv.org/help/api/user-manual.html and https://www.ncbi.nlm.nih.gov/books/NBK25499/.
