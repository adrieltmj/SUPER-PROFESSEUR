# PROMETHEUS V2 — Scientific literature index

Adds opt-in, operator-driven DOI metadata acquisition via Crossref, Europe PMC and DataCite. The old science CLI, corpus and API remain unchanged; reimport into V2 explicitly. No automatic migration, full text, abstracts, author collection, peer-review judgment, training or teaching promotion. DOI-less records are skipped in this release.

## Acquire and query

Use public research topics only. Each invocation sends its query to one provider and requests at most 20 results. The existing bounded HTTPS transport rejects redirects and responses over 256 KiB. No credentials or external requests are required by local search.

    python -m super_professeur.prometheus "quantum mechanics" --provider crossref --allow-network
    python -m super_professeur.prometheus "genomics" --provider europepmc --allow-network
    python -m super_professeur.prometheus "climate data" --provider datacite --allow-network

Authenticated GET /v2/literature/search?q=genomics&limit=10; optional provider=crossref|europepmc|datacite. The portable SQLite inverted title index supports case and accent normalization; ranked by distinct matched query terms. Multiple source records sharing a DOI are grouped without overwriting provenance. Each provider record includes a SHA-256 checksum and ingestion timestamp. A checksum is not external authenticity or scientific verification. The capacity is 10,000 source records; each batch is transactional. No GPU or new dependency.

Provider docs:
- https://www.crossref.org/documentation/retrieve-metadata/rest-api/
- https://europepmc.org/RestfulWebService
- https://support.datacite.org/docs/api-queries

## Limitations and acceptance

CI exercises synthetic responses, deduplication, reindexing, integrity, local authentication and teaching isolation. Live provider smoke tests, DOI-less IDs, pagination, full text licensing, semantic retrieval, citation graphs, autonomous schedules, and a frontend are future work. Do not claim a capability validated by CI until the workflow completes successfully. The index is not a model training dataset.
