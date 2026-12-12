# Scientific Intelligence Core 0.4

PROMETHEUS acquires Crossref bibliographic metadata (DOI, title, year, type) through an operator-triggered command, fixed HTTPS endpoint, maximum 20 records per invocation, 256 KiB response limit, no redirects. No background task or external network is enabled by default. Example (public research topic only):

    python -m super_professeur.science_cli "classical mechanics" --rows 10 --allow-network

The command sends the topic to Crossref. No private or student data should be supplied. No full text or abstracts are collected. The HTTP adapter is tested with simulated responses; live acquisition is not exercised by CI. See https://www.crossref.org/documentation/retrieve-metadata/rest-api/ . Metadata is not proof, peer review, or a license for full text. The separate corpus is bounded to 10,000 records and upserts DOI metadata; no metadata enters the teaching corpus automatically.

HEPHAESTUS/NEWTON: four fixed exact-arithmetic protocols for uniform acceleration, kinetic energy, Ohm law and ideal small-angle pendulum (normalized period squared). Inputs are bounded rational SI quantities. No arbitrary code execution, hardware manipulation or physical experiment. Models are limited to the stated assumptions. Every experiment stores protocol version, inputs, assumptions, output and SHA-256. Reexecution compares checksums using the same implementation; it is not independent replication.

VERITAS: unverified proposals are quarantined in a user-owned registry. A proposal may link only to that user's experiment. No route converts it into a fact. An operator must independently assess the literature, experimental evidence, rights and claims before manually importing a curated teaching summary through the existing knowledge CLI. No autonomous training, automatic scientific validation, original discovery, or scheduled job is implied.

## Authenticated API
GET /v1/science/publications?q=physics
GET /v1/science/protocols
POST /v1/science/experiments with {"protocol":"kinetic-energy-v1","inputs":{"mass":"2","velocity":"3"}}
GET /v1/science/experiments/{id}
POST /v1/science/experiments/{id}/reproduce (empty body)
POST /v1/science/proposals with question, method and optional experiment_id
GET /v1/science/proposals

Local prototype only; no external deployment before security audit. SQLite storage, fixed local limits and existing user isolation. Public metadata is shared; private experiments and hypotheses are isolated.
