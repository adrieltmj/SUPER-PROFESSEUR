# Intelligence Core 0.3
Local deterministic baseline, no external calls or LLM. Ten original editorial summaries referencing public documentation/books; source links are references, not a certification of external review or a license to reproduce books. A curator flag is an operator assertion, not proof. SHA-256 covers each record, not trust in the source. The append-only corpus is bounded to 1000 revisions and uses lexical search; replace with a scalable hybrid index when measured needs warrant it.

## Interfaces
Authenticate through existing /auth endpoints. GET /v1/knowledge/search?q=variables ; POST /v1/tutor with {"topic":"variables Python"} ; POST /v1/research/plan ; POST /v1/practice with {"skill":"python-variables"} ; POST /v1/practice/{id}/submit with {"response":"5"} ; GET /v1/profile. The research endpoint only plans; it neither browses nor discovers. The teacher abstains if no relevant curated reference is found; research can see unreviewed material, clearly labeled. No generated claims are accepted as facts. A search hit is lexical relevance, not semantic entailment.

## Import
Run python -m super_professeur.knowledge_cli docs.json locally with an array of records: id,title,domain,body,source,status,revision,reviewer. Default status unreviewed. Curated imports require --allow-curated and a curator identifier. The local operator must review factual accuracy, licensing and privacy. New revisions increment by one; rejected revisions supersede older records. Do not import sensitive material. The API is local-only.

## Education
Random numeric exercises are single-use, expiring, owned by a user. Distinct successful problems, >=80% accuracy and a >=24h interval yield a conservative retention signal, not a certification. Review recommendations account for prerequisite signals. No proctoring: public code and external assistance can defeat an exam. No adaptive LLM yet; the provider contract remains ready for later integration. Scientific experiments, internet crawling, model fine-tuning and real discovery are explicitly pending.
